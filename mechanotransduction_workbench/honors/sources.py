"""Source manager for the BIOL-240 honors bibliography.

Tracks candidate sources in a small JSON store, reports progress against
the contract requirements (>= 30 sources, >= 70% peer-reviewed), and
formats references in APA 7 style.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from loguru import logger
from pydantic import BaseModel, Field

DEFAULT_SOURCES_PATH = Path("data/honors/sources.json")
SEED_PATH = Path(__file__).with_name("seed_data.json")

SourceType = Literal[
    "journal article", "methods paper", "dataset", "guideline", "other"
]

_SMALL_WORDS = {"a", "an", "the", "and", "or", "of", "in", "on", "for", "to", "with", "by"}


class Source(BaseModel):
    """One bibliography source."""

    authors: list[str] = Field(..., description="Author names, 'First [Middle] Last'")
    year: int
    title: str
    venue: str = Field("", description="Journal, database, or publisher")
    doi: str | None = None
    pmid: str | None = None
    url: str | None = None
    peer_reviewed: bool = False
    source_type: SourceType = "journal article"


class SourceStore:
    """JSON-backed store of sources."""

    def __init__(self, path: Path | str = DEFAULT_SOURCES_PATH):
        self.path = Path(path)
        self.sources: list[Source] = []
        if self.path.exists():
            data = json.loads(self.path.read_text())
            self.sources = [Source(**s) for s in data.get("sources", [])]
            logger.debug("Loaded {} sources from {}", len(self.sources), self.path)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"sources": [s.model_dump(mode="json") for s in self.sources]}
        self.path.write_text(json.dumps(payload, indent=2))

    def add(self, source: Source) -> None:
        self.sources.append(source)

    def stats(self) -> dict:
        """Progress against the contract bibliography requirements."""
        total = len(self.sources)
        peer = sum(1 for s in self.sources if s.peer_reviewed)
        pct = round(100.0 * peer / total, 1) if total else 0.0
        return {
            "total": total,
            "peer_reviewed": peer,
            "peer_reviewed_pct": pct,
            "meets_30": total >= 30,
            "meets_peer_reviewed": total > 0 and pct >= 70.0,
        }

    def export_bibliography(self) -> str:
        """All sources as APA references, sorted by first author surname."""
        ordered = sorted(self.sources, key=_surname_key)
        return "\n\n".join(apa_reference(s) for s in ordered)


def load_seed_sources(store: SourceStore, seed_path: Path | str = SEED_PATH) -> int:
    """Load the seed bibliography (seed_data.json) into a store.

    The seed holds the verified honors library: the research packet's
    sources (Nov 29, 2026) followed by the literature addendum's sources
    (Dec 2, 2026), each with its PubMed metadata. Returns the number of
    sources loaded. Existing sources with the same PMID (or, for
    PMID-less entries, the same title and year) are skipped so seeding
    is idempotent.
    """
    data = json.loads(Path(seed_path).read_text())
    existing_pmids = {s.pmid for s in store.sources if s.pmid}
    existing_titles = {(s.title, s.year) for s in store.sources if not s.pmid}
    loaded = 0
    for item in data.get("sources", []):
        source = Source(**item)
        if source.pmid:
            if source.pmid in existing_pmids:
                continue
            existing_pmids.add(source.pmid)
        elif (source.title, source.year) in existing_titles:
            continue
        store.add(source)
        loaded += 1
    if loaded:
        store.save()
    logger.info("Seeded {} sources into {}", loaded, store.path)
    return loaded


def _surname_key(source: Source) -> str:
    if not source.authors:
        return ""
    return source.authors[0].strip().split()[-1].lower()


def _format_author(name: str) -> str:
    """'John A. Smith' -> 'Smith, J. A.'"""
    parts = name.strip().split()
    if len(parts) == 1:
        return parts[0]
    surname = parts[-1]
    initials = " ".join(f"{part[0].upper()}." for part in parts[:-1] if part)
    return f"{surname}, {initials}"


def _format_authors(authors: list[str]) -> str:
    formatted = [_format_author(a) for a in authors]
    if not formatted:
        return ""
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]}, & {formatted[1]}"
    return ", ".join(formatted[:-1]) + f", & {formatted[-1]}"


def _sentence_case(title: str) -> str:
    """APA sentence case: first word, word after a colon, and proper
    nouns / acronyms (words with internal or all capitals) keep capitals."""
    words = title.split()
    out: list[str] = []
    capitalise_next = True
    for word in words:
        bare = word.strip("\"'([{")
        if capitalise_next:
            out.append(word[0].upper() + word[1:] if word else word)
        elif len(bare) > 1 and (bare.isupper() or any(c.isupper() for c in bare[1:])):
            out.append(word)
        else:
            out.append(word.lower())
        capitalise_next = word.rstrip().endswith(":")
    return " ".join(out)


def _title_case(venue: str) -> str:
    words = venue.split()
    out = []
    for i, word in enumerate(words):
        if i > 0 and word.lower() in _SMALL_WORDS:
            out.append(word.lower())
        else:
            out.append(word[:1].upper() + word[1:])
    return " ".join(out)


def apa_reference(source: Source) -> str:
    """Format one source as an APA 7 reference string.

    Authors (Year). Sentence-case title. *Title Case Venue.* DOI as
    https://doi.org/... when present, otherwise the URL.
    """
    authors = _format_authors(source.authors)
    ref = f"{authors} ({source.year}). {_sentence_case(source.title)}."
    if source.venue:
        ref += f" *{_title_case(source.venue)}*."
    if source.doi:
        doi = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", source.doi.strip())
        ref += f" https://doi.org/{doi}"
    elif source.url:
        ref += f" {source.url}"
    return ref
