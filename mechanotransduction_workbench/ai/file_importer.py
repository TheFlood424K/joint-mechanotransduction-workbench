"""File importer for subscription database exports (RIS, CSV, BibTeX).

Supports importing records from WCU library databases:
- Embase
- Scopus
- Web of Science
- Cochrane Library
- CINAHL
- Any RIS/CSV/BibTeX export from reference managers
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from mechanotransduction_workbench.core.models import PaperMetadata


@dataclass
class ImportedRecord:
    """A record imported from a file, with metadata about its source."""
    paper: PaperMetadata
    source_database: str  # e.g., "Embase", "Scopus", "Web of Science", "Cochrane", "CINAHL"
    search_string_id: str | None = None  # e.g., "String 1A", "String 2", "Supplementary 3a"
    import_timestamp: datetime | None = None
    raw_data: dict[str, Any] | None = None


class FileImporter:
    """Import records from subscription database export files."""

    def __init__(self):
        self.records: list[ImportedRecord] = []

    def import_file(
        self,
        file_path: Path,
        source_database: str,
        search_string_id: str | None = None,
    ) -> list[ImportedRecord]:
        """Import records from a file.

        Args:
            file_path: Path to .ris, .csv, .bib, or .txt file
            source_database: Database name (Embase, Scopus, WoS, Cochrane, CINAHL, etc.)
            search_string_id: Optional search string identifier

        Returns:
            List of imported records
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = file_path.suffix.lower()
        if suffix in (".ris", ".txt"):
            records = self._import_ris(file_path)
        elif suffix == ".csv":
            records = self._import_csv(file_path)
        elif suffix in (".bib", ".bibtex"):
            records = self._import_bibtex(file_path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}. Use .ris, .csv, or .bib")

        imported = []
        for rec in records:
            paper = self._normalize_paper(rec)
            imported_record = ImportedRecord(
                paper=paper,
                source_database=source_database,
                search_string_id=search_string_id,
                import_timestamp=datetime.utcnow(),
                raw_data=rec,
            )
            imported.append(imported_record)

        self.records.extend(imported)
        logger.info(f"Imported {len(imported)} records from {file_path} (source: {source_database})")
        return imported

    def _import_ris(self, file_path: Path) -> list[dict[str, Any]]:
        """Import records from RIS format file."""
        records = []
        current = {}

        with file_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line:
                    if current:
                        records.append(current)
                        current = {}
                    continue

                # RIS format: TAG  - value
                if len(line) >= 6 and line[2:4] == "  -":
                    tag = line[:2].strip()
                    value = line[6:].strip()
                elif len(line) >= 6 and line[2] == "-":
                    tag = line[:2].strip()
                    value = line[6:].strip()
                else:
                    continue

                if tag not in current:
                    current[tag] = []
                current[tag].append(value)

            if current:
                records.append(current)

        return records

    def _import_csv(self, file_path: Path) -> list[dict[str, Any]]:
        """Import records from CSV file."""
        records = []

        with file_path.open("r", encoding="utf-8", errors="replace") as f:
            # Try to detect dialect
            sample = f.read(4096)
            f.seek(0)
            sniffer = csv.Sniffer()
            try:
                dialect = sniffer.sniff(sample)
            except csv.Error:
                dialect = csv.excel

            reader = csv.DictReader(f, dialect=dialect)
            for row in reader:
                # Clean up keys (strip whitespace, lower case)
                cleaned = {k.strip().lower(): v.strip() for k, v in row.items() if v and v.strip()}
                if cleaned:
                    records.append(cleaned)

        return records

    def _import_bibtex(self, file_path: Path) -> list[dict[str, Any]]:
        """Import records from BibTeX file."""
        records = []
        content = file_path.read_text(encoding="utf-8", errors="replace")

        # Simple BibTeX parser - find @article{...} entries
        entries = re.split(r"@\w+\s*\{", content)[1:]  # Skip before first @

        for entry in entries:
            # Find closing brace
            brace_count = 0
            end_pos = 0
            for i, ch in enumerate(entry):
                if ch == "{":
                    brace_count += 1
                elif ch == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        end_pos = i
                        break

            if end_pos == 0:
                continue

            entry_content = entry[:end_pos]
            record = {}

            # Extract citation key
            key_end = entry_content.find(",")
            if key_end > 0:
                record["key"] = entry_content[:key_end].strip()

            # Extract fields
            field_pattern = re.compile(r"(\w+)\s*=\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", re.DOTALL)
            for match in field_pattern.finditer(entry_content):
                field, value = match.groups()
                record[field.lower()] = value.strip()

            if record:
                records.append(record)

        return records

    def _normalize_paper(self, raw: dict[str, Any]) -> PaperMetadata:
        """Normalize imported record to PaperMetadata."""
        # Extract common fields from various formats
        title = self._get_field(raw, ["TI", "title", "Title", "T1"])
        authors = self._get_authors(raw)
        journal = self._get_field(raw, ["JO", "JF", "journal", "Journal", "container-title", "container_title"])
        pmid = self._get_field(raw, ["PMID", "pmid", "PMID", "pubmed_id", "PMID", "id.pmid"])
        doi = self._get_field(raw, ["DOI", "doi", "DOI", "doi", "DOI", "id.doi"])
        pmcid = self._get_field(raw, ["PMCID", "pmcid", "PMCID", "pmc_id"])
        abstract = self._get_field(raw, ["AB", "abstract", "Abstract", "abstract"])
        pub_year = self._parse_year(self._get_field(raw, ["PY", "YR", "year", "Year", "publication_year", "pub_year", "published-print", "published-online"]))
        pub_date = self._parse_date(self._get_field(raw, ["DA", "date", "Date", "publication_date", "published", "pubdate"]))
        url = self._get_field(raw, ["UR", "url", "URL", "link", "Link"])
        keywords = self._get_keywords(raw)
        pmid = self._clean_pmid(pmid)
        doi = self._clean_doi(doi)

        return PaperMetadata(
            pmid=pmid,
            doi=doi,
            title=title or "Unknown Title",
            authors=authors,
            journal=journal,
            publication_year=pub_year,
            publication_date=pub_date,
            abstract=abstract,
            url=url,
            keywords=keywords,
        )

    def _get_field(self, data: dict, keys: list[str]) -> str | None:
        """Get field trying multiple possible keys."""
        for key in keys:
            val = data.get(key)
            if val:
                if isinstance(val, list):
                    return val[0] if val else None
                return val
        return None

    def _get_authors(self, data: dict) -> list[str]:
        """Extract authors from various formats."""
        authors = []

        # RIS format: AU repeated
        if "AU" in data:
            au = data["AU"]
            if isinstance(au, list):
                authors.extend(au)
            else:
                authors.append(au)

        # CSV: authors, author, Author, authors
        for key in ["authors", "author", "Author", "Authors", "AU"]:
            val = data.get(key)
            if val:
                if isinstance(val, list):
                    authors.extend(val)
                else:
                    # Split by semicolon or comma
                    authors.extend([a.strip() for a in re.split(r"[;,]", str(val)) if a.strip()])
                break

        # BibTeX: author field
        if "author" in data:
            author_str = str(data["author"])
            # Split by " and " (BibTeX format)
            authors.extend([a.strip() for a in re.split(r"\s+and\s+", author_str) if a.strip()])

        # Filter and deduplicate
        seen = set()
        unique = []
        for a in authors:
            a = a.strip()
            if a and a not in seen:
                seen.add(a)
                unique.append(a)
        return unique

    def _get_keywords(self, data: dict) -> list[str]:
        """Extract keywords from various formats."""
        keywords = []

        for key in ["KW", "keywords", "Keywords", "DE", "keyword", "Keyword", "subject", "Subject"]:
            val = data.get(key)
            if val:
                if isinstance(val, list):
                    keywords.extend(val)
                else:
                    # Split by semicolon, comma, or pipe
                    keywords.extend([k.strip() for k in re.split(r"[;,|]", str(val)) if k.strip()])

        # Filter and deduplicate
        seen = set()
        unique = []
        for k in keywords:
            k = k.strip()
            if k and k not in seen:
                seen.add(k)
                unique.append(k)
        return unique

    def _clean_pmid(self, pmid: str | None) -> str | None:
        if not pmid:
            return None
        digits = "".join(ch for ch in str(pmid) if ch.isdigit())
        return digits or None

    def _clean_doi(self, doi: str | None) -> str | None:
        if not doi:
            return None
        doi = doi.strip().lower()
        for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
            if doi.startswith(prefix):
                doi = doi[len(prefix):]
        return doi or None

    def _parse_year(self, val: str | None) -> int | None:
        if not val:
            return None
        match = re.search(r"\b(19|20)\d{2}\b", str(val))
        return int(match.group()) if match else None

    def _parse_date(self, val: str | None) -> datetime | None:
        if not val:
            return None
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%Y.%m.%d", "%b %d, %Y", "%B %d, %Y"):
            try:
                return datetime.strptime(val.strip(), fmt)
            except ValueError:
                continue
        return None


def import_subscription_files(
    file_paths: list[Path],
    source_database: str,
    search_string_id: str | None = None,
) -> list[ImportedRecord]:
    """Convenience function to import multiple files."""
    importer = FileImporter()
    all_records = []
    for path in file_paths:
        records = importer.import_file(path, source_database, search_string_id)
        all_records.extend(records)
    return all_records