"""Europe PMC API client for literature retrieval (free, no API key required)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.models import PaperMetadata


class EuropePMCClient:
    """Client for Europe PMC API (https://www.ebi.ac.uk/europepmc/webservices/rest).

    Free, no API key required. JSON output with resultType=core.
    Rate limit: polite usage, ~3 req/s.
    """

    BASE_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    MAX_PER_PAGE = 1000

    def __init__(self, email: str | None = None):
        self.email = email or settings.ncbi_email
        self.rate_limit = 3.0
        self._last_request_time = 0.0

        mailto = f"mailto:{self.email}" if self.email else ""
        self.client = httpx.AsyncClient(
            timeout=60.0,  # Europe PMC can be slower
            headers={"User-Agent": f"MechanotransductionWorkbench/0.1 ({mailto})"}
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
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperMetadata]:
        """Search Europe PMC and return PaperMetadata objects."""
        await self._rate_limit()

        # Build query with date filters
        full_query = query
        if date_from:
            full_query += f" FIRST_PDATE:[{date_from.strftime('%Y-%m-%d')} TO *]"
        if date_to:
            full_query += f" FIRST_PDATE:[* TO {date_to.strftime('%Y-%m-%d')}]"

        params = {
            "query": full_query,
            "resultType": "core",  # JSON output with core fields
            "pageSize": min(max_results, self.MAX_PER_PAGE),
            "page": (offset // self.MAX_PER_PAGE) + 1,
            "format": "json",
        }

        if self.email:
            params["email"] = self.email

        logger.info(f"Europe PMC search: {query[:100]}")
        response = await self.client.get(self.BASE_URL, params=params)
        response.raise_for_status()
        data = response.json()

        papers = []
        for item in data.get("resultList", {}).get("result", []):
            paper = self._parse_result(item)
            if paper:
                papers.append(paper)

        logger.info(f"Europe PMC search returned {len(papers)} papers for query: {query[:100]}")
        return papers

    def _parse_result(self, item: dict[str, Any]) -> PaperMetadata | None:
        """Parse Europe PMC result into PaperMetadata."""
        try:
            title = item.get("title", "Unknown Title")

            # Authors
            authors = []
            author_string = item.get("authorString", "")
            if author_string:
                # Split by comma, clean up
                authors = [a.strip() for a in author_string.split(",") if a.strip()]

            # IDs
            pmid = item.get("pmid")
            pmcid = item.get("pmcid")
            doi = item.get("doi")

            # Publication year/date
            pub_year = None
            pub_date = None
            if item.get("firstPublicationDate"):
                try:
                    pub_date = datetime.fromisoformat(item["firstPublicationDate"][:10])
                    pub_year = pub_date.year
                except (ValueError, AttributeError):
                    pass

            # Abstract
            abstract = item.get("abstractText")

            # Journal
            journal = item.get("journalTitle")

            # Keywords
            keywords = []
            if item.get("keywordList"):
                for kw in item.get("keywordList", {}).get("keyword", []):
                    if isinstance(kw, str):
                        keywords.append(kw)
                    elif isinstance(kw, dict) and kw.get("#text"):
                        keywords.append(kw["#text"])

            # Source/type flags
            source = item.get("source", "")
            is_open_access = item.get("isOpenAccess", "N") == "Y"

            # Publication type for peer-review tracking
            pub_type = item.get("pubType", "")

            return PaperMetadata(
                pmid=pmid,
                pmcid=pmcid,
                doi=doi,
                title=title,
                authors=authors,
                journal=journal,
                publication_year=item.get("pubYear"),
                publication_date=pub_date,
                abstract=abstract,
                url=f"https://europepmc.org/article/{pmid}" if pmid else (f"https://europepmc.org/article/PMC/{pmcid}" if pmcid else None),
                keywords=keywords,
                source_database="EuropePMC",
                is_open_access=is_open_access,
                publication_type=pub_type,
            )
        except Exception as e:
            logger.warning(f"Failed to parse Europe PMC result: {e}")
            return None

    async def get_by_id(self, identifier: str, id_type: str = "pmid") -> PaperMetadata | None:
        """Get a single record by ID."""
        await self._rate_limit()

        if id_type.lower() == "pmid":
            query = f"EXT_ID:{identifier} SRC:MED"
        elif id_type.lower() == "pmcid":
            query = f"EXT_ID:{identifier} SRC:PMC"
        elif id_type.lower() == "doi":
            query = f"DOI:{identifier}"
        else:
            raise ValueError(f"Unknown id_type: {id_type}")

        params = {
            "query": query,
            "resultType": "core",
            "pageSize": 1,
            "format": "json",
        }

        response = await self.client.get(self.BASE_URL, params=params)
        response.raise_for_status()
        data = response.json()

        results = data.get("resultList", {}).get("result", [])
        if results:
            return self._parse_result(results[0])
        return None

    async def close(self):
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


import asyncio