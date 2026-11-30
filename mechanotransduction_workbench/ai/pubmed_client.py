"""NCBI PubMed API client for literature retrieval."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import defusedxml.ElementTree as ET
import httpx
from defusedxml.common import DefusedXmlException
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.models import PaperMetadata


class PubMedClient:
    """Client for NCBI E-utilities API (PubMed)."""

    BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    def __init__(self, api_key: str | None = None, email: str | None = None):
        self.api_key = api_key or settings.ncbi_api_key
        self.email = email or settings.ncbi_email
        self.rate_limit = settings.pubmed_rate_limit
        self._last_request_time = 0.0

        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": f"MechanotransductionWorkbench/0.1 (mailto:{self.email})"}
        )

    async def _rate_limit(self):
        """Enforce rate limiting."""
        import time
        min_interval = 1.0 / self.rate_limit
        elapsed = time.time() - self._last_request_time
        if elapsed < min_interval:
            await asyncio.sleep(min_interval - elapsed)
        self._last_request_time = time.time()

    def _build_params(self, base_params: dict[str, Any]) -> dict[str, Any]:
        """Build request parameters with API key and email."""
        params = base_params.copy()
        if self.api_key:
            params["api_key"] = self.api_key
        if self.email:
            params["email"] = self.email
        return params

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
        sort: str = "relevance",
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[str]:
        """Search PubMed and return list of PMIDs."""
        await self._rate_limit()

        # Build query with date filters
        full_query = query
        if date_from:
            full_query += f" AND {date_from.strftime('%Y/%m/%d')}[Date - Publication]"
        if date_to:
            full_query += f" AND {date_to.strftime('%Y/%m/%d')}[Date - Publication]"

        params = self._build_params({
            "db": "pubmed",
            "term": full_query,
            "retmax": max_results,
            "retstart": offset,
            "sort": sort,
            "retmode": "json",
        })

        response = await self.client.get(f"{self.BASE_URL}/esearch.fcgi", params=params)
        response.raise_for_status()
        data = response.json()

        pmids = data.get("esearchresult", {}).get("idlist", [])
        logger.info(f"PubMed search returned {len(pmids)} PMIDs for query: {query[:100]}")
        return pmids

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError))
    )
    async def fetch_details(self, pmids: list[str]) -> list[PaperMetadata]:
        """Fetch detailed records for PMIDs."""
        if not pmids:
            return []

        await self._rate_limit()

        params = self._build_params({
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "rettype": "abstract",
        })

        response = await self.client.get(f"{self.BASE_URL}/efetch.fcgi", params=params)
        response.raise_for_status()

        return self._parse_xml(response.text)

    def _parse_xml(self, xml_text: str) -> list[PaperMetadata]:
        """Parse PubMed XML response into PaperMetadata objects."""
        papers = []

        try:
            root = ET.fromstring(xml_text)
        except (ET.ParseError, DefusedXmlException) as e:
            logger.error(f"Failed to parse PubMed XML: {e}")
            return papers

        for article in root.findall(".//PubmedArticle"):
            try:
                paper = self._parse_article(article)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.warning(f"Failed to parse article: {e}")
                continue

        return papers

    def _parse_article(self, article_elem: ET.Element) -> PaperMetadata | None:
        """Parse a single PubmedArticle element."""
        # PMID
        pmid_elem = article_elem.find(".//PMID")
        pmid = pmid_elem.text if pmid_elem is not None else None

        # Title
        title_elem = article_elem.find(".//ArticleTitle")
        title = title_elem.text if title_elem is not None else "Unknown Title"

        # Authors
        authors = []
        for author in article_elem.findall(".//Author"):
            last_name = author.find("LastName")
            fore_name = author.find("ForeName")
            initials = author.find("Initials")
            if last_name is not None:
                name = last_name.text
                if fore_name is not None:
                    name = f"{fore_name.text} {name}"
                elif initials is not None:
                    name = f"{initials.text} {name}"
                authors.append(name)

        # Journal
        journal_elem = article_elem.find(".//Journal/Title")
        journal = journal_elem.text if journal_elem is not None else None

        # Publication date
        pub_date = None
        pub_year = None
        pub_date_elem = article_elem.find(".//PubDate")
        if pub_date_elem is not None:
            year_elem = pub_date_elem.find("Year")
            month_elem = pub_date_elem.find("Month")
            day_elem = pub_date_elem.find("Day")
            try:
                year = int(year_elem.text) if year_elem is not None else None
                month = int(month_elem.text) if month_elem is not None else 1
                day = int(day_elem.text) if day_elem is not None else 1
                if year:
                    pub_year = year
                    pub_date = datetime(year, month, day)
            except (ValueError, TypeError):
                pass

        # DOI
        doi = None
        for id_elem in article_elem.findall(".//ArticleId"):
            if id_elem.get("IdType") == "doi":
                doi = id_elem.text
                break

        # Abstract
        abstract_elem = article_elem.find(".//Abstract/AbstractText")
        abstract = abstract_elem.text if abstract_elem is not None else None
        if abstract is None:
            # Try multiple abstract sections
            abstracts = []
            for abs_elem in article_elem.findall(".//Abstract/AbstractText"):
                label = abs_elem.get("Label", "")
                text = abs_elem.text or ""
                if label:
                    abstracts.append(f"{label}: {text}")
                else:
                    abstracts.append(text)
            if abstracts:
                abstract = "\n\n".join(abstracts)

        # Keywords
        keywords = []
        for kw_elem in article_elem.findall(".//Keyword"):
            if kw_elem.text:
                keywords.append(kw_elem.text)

        # Mesh terms
        for mesh in article_elem.findall(".//MeshHeading/DescriptorName"):
            if mesh.text:
                keywords.append(mesh.text)

        return PaperMetadata(
            pmid=pmid,
            doi=doi,
            title=title,
            authors=authors,
            journal=journal,
            publication_year=pub_year,
            publication_date=pub_date,
            abstract=abstract,
            url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else None,
            keywords=keywords,
        )

    async def search_and_fetch(
        self,
        query: str,
        max_results: int = 50,
        **kwargs
    ) -> list[PaperMetadata]:
        """Convenience method: search and fetch in one call."""
        pmids = await self.search(query, max_results=max_results, **kwargs)
        return await self.fetch_details(pmids)

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


import asyncio  # Moved here to avoid circular import
