"""Crossref API client for DOI metadata enrichment (no API key required)."""

from __future__ import annotations

from typing import Any

import httpx
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mechanotransduction_workbench.core.config import settings


class CrossrefClient:
    """Client for Crossref Metadata API (https://api.crossref.org).

    Free, no API key required. Rate limit: polite pool ~50 req/s.
    """

    BASE_URL = "https://api.crossref.org/works"
    MAX_PER_PAGE = 1000

    def __init__(self, email: str | None = None):
        self.email = email or settings.ncbi_email
        self.rate_limit = 50.0
        self._last_request_time = 0.0

        mailto = f"mailto:{self.email}" if self.email else ""
        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": f"MechanotransductionWorkbench/0.1 ({mailto})"}
        )

    async def _rate_limit(self):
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
    async def get_by_doi(self, doi: str) -> dict[str, Any] | None:
        """Get full Crossref metadata for a DOI."""
        await self._rate_limit()

        # Clean DOI
        if doi.startswith("https://doi.org/"):
            doi = doi[16:]
        elif doi.startswith("doi:"):
            doi = doi[4:]

        params = {}
        if self.email:
            params["mailto"] = self.email

        logger.info(f"Crossref lookup: {doi}")
        response = await self.client.get(f"{self.BASE_URL}/{doi}", params=params)

        if response.status_code == 404:
            return None
        response.raise_for_status()

        data = response.json()
        return data.get("message")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError))
    )
    async def search_by_title(self, title: str, max_results: int = 10) -> list[dict[str, Any]]:
        """Search Crossref by title."""
        await self._rate_limit()

        params = {
            "query.title": title,
            "rows": min(max_results, self.MAX_PER_PAGE),
        }
        if self.email:
            params["mailto"] = self.email

        response = await self.client.get(self.BASE_URL, params=params)
        response.raise_for_status()
        data = response.json()

        return data.get("message", {}).get("items", [])

    async def enrich_paper_metadata(
        self,
        title: str | None = None,
        doi: str | None = None,
    ) -> dict[str, Any] | None:
        """Enrich paper metadata via Crossref lookup.

        Tries DOI first, then title search as fallback.
        Returns normalized metadata dict or None.
        """
        # Try DOI lookup first
        if doi:
            result = await self.get_by_doi(doi)
            if result:
                return self._normalize_crossref(result)

        # Fallback to title search
        if title:
            results = await self.search_by_title(title, max_results=1)
            if results:
                return self._normalize_crossref(results[0])

        return None

    def _normalize_crossref(self, item: dict[str, Any]) -> dict[str, Any]:
        """Normalize Crossref item to standard metadata fields."""
        # Extract authors
        authors = []
        for author in item.get("author", []):
            given = author.get("given", "")
            family = author.get("family", "")
            if given or family:
                authors.append(f"{given} {family}".strip())

        # Extract DOI
        doi = item.get("DOI")
        if doi and doi.startswith("https://doi.org/"):
            doi = doi[16:]

        # Publication date
        pub_year = None
        pub_date = None
        date_parts = item.get("published-print", {}).get("date-parts", [[]]) or \
                     item.get("published-online", {}).get("date-parts", [[]]) or \
                     item.get("published", {}).get("date-parts", [[]])
        if date_parts and date_parts[0]:
            pub_year = date_parts[0][0]
            try:
                pub_date = datetime(*date_parts[0][:3])
            except (ValueError, TypeError):
                pass

        return {
            "doi": doi,
            "title": item.get("title", [""])[0] if item.get("title") else None,
            "authors": authors,
            "journal": item.get("container-title", [""])[0] if item.get("container-title") else None,
            "publication_year": pub_year,
            "publication_date": pub_date,
            "publisher": item.get("publisher"),
            "type": item.get("type"),
            "issn": item.get("ISSN", [""])[0] if item.get("ISSN") else None,
            "url": item.get("URL"),
            "references_count": item.get("references-count"),
            "is_referenced_by_count": item.get("is-referenced-by-count"),
        }

    async def close(self):
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


import asyncio
from datetime import datetime