"""Semantic Scholar API client for literature retrieval."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.models import PaperMetadata


class SemanticScholarClient:
    """Client for Semantic Scholar API."""

    BASE_URL = "https://api.semanticscholar.org/graph/v1"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.semantic_scholar_api_key
        self.rate_limit = settings.semantic_scholar_rate_limit
        self._last_request_time = 0.0

        if not self.api_key:
            logger.warning("Semantic Scholar API key not configured - requests will be unauthenticated and subject to strict rate limits")

        headers = {"User-Agent": "MechanotransductionWorkbench/0.1"}
        if self.api_key:
            headers["x-api-key"] = self.api_key

        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers=headers
        )

    async def _rate_limit(self):
        """Enforce rate limiting."""
        import time
        min_interval = 1.0 / self.rate_limit
        elapsed = time.time() - self._last_request_time
        if elapsed < min_interval:
            await asyncio.sleep(min_interval - elapsed)
        self._last_request_time = time.time()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError))
    )
    async def search(
        self,
        query: str,
        max_results: int = 100,
        offset: int = 0,
        fields: list[str] | None = None,
        year_from: int | None = None,
        year_to: int | None = None,
    ) -> list[PaperMetadata]:
        """Search Semantic Scholar and return PaperMetadata objects."""
        await self._rate_limit()

        default_fields = [
            "paperId", "title", "venue", "year", "authors", "abstract",
            "url", "citationCount", "influentialCitationCount",
            "fieldsOfStudy", "publicationTypes", "publicationDate"
        ]

        params = {
            "query": query,
            "limit": min(max_results, 100),
            "offset": offset,
            "fields": ",".join(fields or default_fields),
        }

        if year_from or year_to:
            year_filter = ""
            if year_from:
                year_filter += f">{year_from}"
            if year_to:
                year_filter += f"<{year_to}"
            params["year"] = year_filter

        response = await self.client.get(f"{self.BASE_URL}/paper/search", params=params)
        response.raise_for_status()
        data = response.json()

        papers = []
        for item in data.get("data", []):
            paper = self._parse_paper(item)
            if paper:
                papers.append(paper)

        logger.info(f"Semantic Scholar search returned {len(papers)} papers for query: {query[:100]}")
        return papers

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError))
    )
    async def get_paper(self, paper_id: str, fields: list[str] | None = None) -> PaperMetadata | None:
        """Get a single paper by Semantic Scholar ID."""
        await self._rate_limit()

        default_fields = [
            "paperId", "title", "venue", "year", "authors", "abstract",
            "url", "citationCount", "influentialCitationCount",
            "fieldsOfStudy", "publicationTypes", "publicationDate",
            "externalIds", "references", "citations"
        ]

        params = {"fields": ",".join(fields or default_fields)}

        response = await self.client.get(f"{self.BASE_URL}/paper/{paper_id}", params=params)
        if response.status_code == 404:
            return None
        response.raise_for_status()

        return self._parse_paper(response.json())

    def _parse_paper(self, data: dict[str, Any]) -> PaperMetadata | None:
        """Parse Semantic Scholar paper data."""
        try:
            # Authors
            authors = []
            for author in data.get("authors", []):
                name = author.get("name")
                if name:
                    authors.append(name)

            # Publication date
            pub_date = None
            pub_year = data.get("year")
            if data.get("publicationDate"):
                try:
                    pub_date = datetime.fromisoformat(data["publicationDate"].replace("Z", "+00:00"))
                except ValueError:
                    pass

            # External IDs
            pmid = None
            doi = None
            external_ids = data.get("externalIds", {})
            if external_ids:
                pmid = external_ids.get("PubMed")
                doi = external_ids.get("DOI")

            return PaperMetadata(
                pmid=pmid,
                doi=doi,
                title=data.get("title", "Unknown Title"),
                authors=authors,
                journal=data.get("venue"),
                publication_year=pub_year,
                publication_date=pub_date,
                abstract=data.get("abstract"),
                url=data.get("url"),
                keywords=data.get("fieldsOfStudy", []),
            )
        except Exception as e:
            logger.warning(f"Failed to parse Semantic Scholar paper: {e}")
            return None

    async def get_citations(self, paper_id: str, max_results: int = 100) -> list[PaperMetadata]:
        """Get papers that cite the given paper."""
        await self._rate_limit()

        params = {
            "limit": min(max_results, 1000),
            "fields": "paperId,title,venue,year,authors,abstract,url,citationCount"
        }

        response = await self.client.get(f"{self.BASE_URL}/paper/{paper_id}/citations", params=params)
        response.raise_for_status()
        data = response.json()

        papers = []
        for item in data.get("data", []):
            citing_paper = item.get("citingPaper")
            if citing_paper:
                paper = self._parse_paper(citing_paper)
                if paper:
                    papers.append(paper)

        return papers

    async def get_references(self, paper_id: str, max_results: int = 100) -> list[PaperMetadata]:
        """Get papers referenced by the given paper."""
        await self._rate_limit()

        params = {
            "limit": min(max_results, 1000),
            "fields": "paperId,title,venue,year,authors,abstract,url,citationCount"
        }

        response = await self.client.get(f"{self.BASE_URL}/paper/{paper_id}/references", params=params)
        response.raise_for_status()
        data = response.json()

        papers = []
        for item in data.get("data", []):
            cited_paper = item.get("citedPaper")
            if cited_paper:
                paper = self._parse_paper(cited_paper)
                if paper:
                    papers.append(paper)

        return papers

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


import asyncio  # Moved here to avoid circular import
