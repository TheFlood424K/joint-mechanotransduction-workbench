"""OpenAlex API client for literature retrieval (no API key required, polite pool)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.models import PaperMetadata


class OpenAlexClient:
    """Client for OpenAlex API (https://api.openalex.org/works).

    Free, no API key required. Polite pool: include mailto param for contact.
    Rate limit: 100k requests/day polite pool, 10 req/s burst.
    """

    BASE_URL = "https://api.openalex.org/works"
    MAX_PER_PAGE = 200

    def __init__(self, email: str | None = None):
        self.email = email or settings.ncbi_email
        self.rate_limit = 10.0  # 10 req/s polite pool
        self._last_request_time = 0.0

        mailto = f"mailto:{self.email}" if self.email else ""
        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers={
                "User-Agent": f"MechanotransductionWorkbench/0.1 ({mailto})"
            }
        )

    async def _rate_limit(self):
        """Enforce rate limiting (10 req/s polite pool)."""
        import time
        min_interval = 1.0 / self.rate_limit
        elapsed = time.time() - self._last_request_time
        if elapsed < min_interval:
            await asyncio.sleep(min_interval - elapsed)
        self._last_request_time = time.time()

    def _build_filter(self, **filters: str | None) -> str | None:
        """Build OpenAlex filter string from kwargs."""
        parts = []
        for key, value in filters.items():
            if value is not None:
                parts.append(f"{key}:{value}")
        return ",".join(parts) if parts else None

    def _build_query(self, query: str, date_from: datetime | None = None, date_to: datetime | None = None) -> str:
        """Build OpenAlex search query string."""
        parts = [query] if query else []
        if date_from:
            parts.append(f"from_publication_date:{date_from.strftime('%Y-%m-%d')}")
        if date_to:
            parts.append(f"to_publication_date:{date_to.strftime('%Y-%m-%d')}")
        return " ".join(parts) if parts else ""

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
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperMetadata]:
        """Search OpenAlex and return PaperMetadata objects."""
        await self._rate_limit()

        full_query = self._build_query(query, date_from, date_to)
        params = {
            "filter": self._build_filter(
                has_abstract="true",
                type="article",  # journal articles only
            ),
            "search": full_query,
            "per-page": min(max_results, self.MAX_PER_PAGE),
            "page": (offset // self.MAX_PER_PAGE) + 1,
        }

        if self.email:
            params["mailto"] = self.email

        logger.info(f"OpenAlex search: {query[:100]}")
        response = await self.client.get(self.BASE_URL, params=params)
        response.raise_for_status()
        data = response.json()

        papers = []
        for item in data.get("results", []):
            paper = self._parse_work(item)
            if paper:
                papers.append(paper)

        logger.info(f"OpenAlex search returned {len(papers)} papers for query: {query[:100]}")
        return papers

    def _parse_work(self, item: dict[str, Any]) -> PaperMetadata | None:
        """Parse OpenAlex work into PaperMetadata."""
        try:
            # Extract basic metadata
            title = item.get("title", "Unknown Title")

            # Authors
            authors = []
            for authorship in item.get("authorships", []):
                author_name = authorship.get("author", {}).get("display_name")
                if author_name:
                    authors.append(author_name)

            # DOI
            doi = item.get("doi")
            if doi and doi.startswith("https://doi.org/"):
                doi = doi[16:]

            # Publication year
            pub_year = item.get("publication_year")

            # Publication date
            pub_date = None
            if item.get("publication_date"):
                try:
                    pub_date = datetime.fromisoformat(item["publication_date"])
                except ValueError:
                    pass

            # Abstract (reconstruct from inverted index)
            abstract = self._reconstruct_abstract(item.get("abstract_inverted_index"))

            # Journal/venue
            venue = item.get("host_venue", {}).get("display_name")

            # Keywords/concepts
            keywords = [c.get("display_name") for c in item.get("concepts", []) if c.get("display_name")]

            # OpenAlex ID
            openalex_id = item.get("id", "").replace("https://openalex.org/", "")

            # PMID (if available via external_ids)
            pmid = None
            ext_ids = item.get("ids", {})
            if ext_ids.get("pmid"):
                pmid = str(ext_ids["pmid"])

            return PaperMetadata(
                pmid=pmid,
                doi=doi,
                title=title,
                authors=authors,
                journal=venue,
                publication_year=pub_year,
                publication_date=pub_date,
                abstract=abstract,
                url=f"https://openalex.org/{openalex_id}" if openalex_id else None,
                keywords=keywords,
            )
        except Exception as e:
            logger.warning(f"Failed to parse OpenAlex work: {e}")
            return None

    def _reconstruct_abstract(self, inverted_index: dict[str, list[int]] | None) -> str | None:
        """Reconstruct abstract from OpenAlex inverted index."""
        if not inverted_index:
            return None

        # Build word -> positions mapping
        max_pos = 0
        for word, positions in inverted_index.items():
            for pos in positions:
                max_pos = max(max_pos, pos)

        words = [None] * (max_pos + 1)
        for word, positions in inverted_index.items():
            for pos in positions:
                words[pos] = word

        # Join non-None words
        abstract_words = [w for w in words if w is not None]
        return " ".join(abstract_words) if abstract_words else None

    async def get_by_doi(self, doi: str) -> PaperMetadata | None:
        """Get a single work by DOI."""
        await self._rate_limit()

        # Clean DOI
        if doi.startswith("https://doi.org/"):
            doi = doi[16:]
        elif doi.startswith("doi:"):
            doi = doi[4:]

        params = {}
        if self.email:
            params["mailto"] = self.email

        response = await self.client.get(f"{self.BASE_URL}/https://doi.org/{doi}", params=params)
        if response.status_code == 404:
            return None
        response.raise_for_status()

        return self._parse_work(response.json())

    async def get_by_pmid(self, pmid: str) -> PaperMetadata | None:
        """Get a single work by PMID."""
        await self._rate_limit()

        params = {}
        if self.email:
            params["mailto"] = self.email

        response = await self.client.get(f"{self.BASE_URL}/pmid:{pmid}", params=params)
        if response.status_code == 404:
            return None
        response.raise_for_status()

        return self._parse_work(response.json())

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


import asyncio  # Moved to avoid circular import