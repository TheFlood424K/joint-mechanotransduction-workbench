"""Source manager for the BIOL-240 honors bibliography.

Tracks candidate sources in a small JSON store, reports progress against
the contract requirements (>= 30 sources, >= 70% peer-reviewed), and
formats references in APA 7 style.

Every seeded source also carries a RAVEN assessment (Reputation, Ability
to observe, Vested interest, Expertise, Neutrality) and the recorded
basis for its peer-reviewed status. A source is RAVEN-flagged when any
criterion clearly fails; flagged sources stay in the library with the
reason recorded rather than being silently passed or dropped. The seed
assessments were generated on 2026-12-02 from PubMed metadata
(publication types, grant agencies, author affiliations) for the
PubMed-indexed sources, and from the publisher's page plus an
independent citation-index record for the one non-PubMed source.

The library also holds a small non-peer-reviewed tier (preprints and
conference meeting abstracts, mined 2026-12-02), each verified at its
DOI or stable programme page, carrying ``peer_reviewed=False`` with the
basis recorded, and RAVEN-flagged on reputation. ``stats()`` reports
that tier's size and share alongside the contract's >= 70%
peer-reviewed requirement, which the tier does not endanger.

A second mining pass (2026-12-03) added 49 peer-reviewed sources for
the project's other modules — physics, chemistry/pharmacology,
treatments, epidemiology, and methods — each carrying a ``module``
tag (the original 116 sources predate the tag and carry ``None``).
``stats()`` reports the per-module counts alongside the totals.

A Dec 3, 2026 shear-stress deep dive then added 5 more peer-reviewed
sources, also module-tagged (physics 4, chemistry 1): the Palo Alto
fluid-shear pair (Smith 1995, the apparatus paper, PMID 8544017;
Mohtai 1996, IL-6 induction at 1.6 Pa, PMID 8618168), Wang 2010 on
the COX-2/PGE2/EP2-EP3 route from shear to IL-6 (PMID 20516073),
Estell 2017 on synoviocyte shear sensing (PMID 28716465), and Piluso
2025 on synovial fibroblasts in a synovium-on-chip model (DOI-only;
its journal is not MEDLINE-indexed). The deep dive's two other key
papers — Takahashi 1998 (PMID 9709180) and Kunitomo 2009 (PMID
19997826) — were already in the library and were not duplicated.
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


RAVEN_CRITERIA = (
    "reputation",
    "ability_to_observe",
    "vested_interest",
    "expertise",
    "neutrality",
)


class RavenCriterion(BaseModel):
    """One RAVEN criterion verdict for a source."""

    status: Literal["pass", "flag"]
    note: str = ""


class RavenAssessment(BaseModel):
    """RAVEN source evaluation: five criteria plus the overall verdict.

    ``overall`` is "flagged" when any criterion is a clear fail (status
    "flag"); flagged sources remain in the bibliography with the failing
    criteria and their notes visible.
    """

    criteria: dict[str, RavenCriterion]
    overall: Literal["pass", "flagged"]

    def flags(self) -> dict[str, str]:
        """Criterion name -> note, for the criteria that failed."""
        return {
            name: crit.note
            for name, crit in self.criteria.items()
            if crit.status == "flag"
        }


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
    peer_reviewed_basis: str = Field(
        "", description="Why this source counts as peer-reviewed (or not)"
    )
    verification_route: str = Field(
        "", description="How the source's existence was verified, e.g. 'pubmed'"
    )
    module: str | None = Field(
        None,
        description="Module tag for sources seeded by the 2026-12-03 mining "
        "pass (physics, chemistry, treatments, epidemiology, methods); "
        "None for the original library",
    )
    raven: RavenAssessment | None = None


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
        """Progress against the contract bibliography requirements.

        Includes the RAVEN roll-up: how many sources carry an
        assessment, how many pass cleanly, and one entry per flagged
        source naming the failing criteria and their notes. Also
        reports the non-peer-reviewed tier (preprints and conference
        abstracts): its count and its share of the library, next to
        the overall peer-reviewed percentage.
        """
        total = len(self.sources)
        peer = sum(1 for s in self.sources if s.peer_reviewed)
        pct = round(100.0 * peer / total, 1) if total else 0.0
        non_peer = total - peer
        non_peer_pct = round(100.0 * non_peer / total, 1) if total else 0.0
        assessed = [s for s in self.sources if s.raven is not None]
        by_module: dict[str, int] = {}
        for source in self.sources:
            if source.module:
                by_module[source.module] = by_module.get(source.module, 0) + 1
        flagged = []
        for source in assessed:
            if source.raven.overall == "flagged":
                flagged.append(
                    {
                        "label": _short_label(source),
                        "pmid": source.pmid,
                        "doi": source.doi,
                        "flags": source.raven.flags(),
                    }
                )
        return {
            "total": total,
            "peer_reviewed": peer,
            "peer_reviewed_pct": pct,
            "non_peer_reviewed": non_peer,
            "non_peer_reviewed_pct": non_peer_pct,
            "meets_30": total >= 30,
            "meets_peer_reviewed": total > 0 and pct >= 70.0,
            "raven_assessed": len(assessed),
            "raven_pass": len(assessed) - len(flagged),
            "raven_flagged": len(flagged),
            "raven_flagged_sources": flagged,
            "by_module": by_module,
        }

    def export_bibliography(self) -> str:
        """All sources as APA references, sorted by first author surname."""
        ordered = sorted(self.sources, key=_surname_key)
        return "\n\n".join(apa_reference(s) for s in ordered)


def load_seed_sources(store: SourceStore, seed_path: Path | str = SEED_PATH) -> int:
    """Load the seed bibliography (seed_data.json) into a store.

    The seed holds the verified honors library: the research packet's
    sources (Nov 29, 2026), the literature addendum's sources (Dec 2,
    2026), the Dec 2 widening pass (the addendum's three excluded
    PMIDs re-verified on PubMed, six further sources whose PubMed
    records the addendum search did not retrieve, and one source
    verified via its publisher's page plus a citation index because it
    is not PubMed-indexed), the Dec 2 non-peer-reviewed tier
    (preprints and conference meeting abstracts, each verified at its
    DOI or stable programme page and seeded with
    ``peer_reviewed=False``), three further peer-reviewed sources
    from a Dec 2 forward-citation chase over the project's key works
    (Kondo 2023; Savadipour 2023; Guo 2024 — three other chase finds,
    Nims 2024, Yan 2026, and Zhang 2026, were already in the library),
    Shen 2026 (seeded Dec 2 after verification on PubMed), and 49
    peer-reviewed sources from the Dec 3, 2026 mining pass 2 covering
    the project's other modules — physics (11, including the
    Haselwandter 2022 membrane-footprint companion, PMID 36166475,
    verified by PubMed efetch), chemistry/pharmacology (11),
    treatments (10), epidemiology (7), and methods (10) — each
    carrying its ``module`` tag. Every entry carries its PubMed metadata
    where available, a RAVEN assessment, and the basis for its
    peer-reviewed status. Returns the number of sources loaded.
    Existing sources with the same PMID (or, for PMID-less entries, the
    same title and year) are skipped so seeding is idempotent.
    """
    data = json.loads(Path(seed_path).read_text())
    by_pmid = {s.pmid: s for s in store.sources if s.pmid}
    by_title = {(s.title, s.year): s for s in store.sources if not s.pmid}
    loaded = 0
    updated = 0
    for item in data.get("sources", []):
        source = Source(**item)
        existing = None
        if source.pmid:
            existing = by_pmid.get(source.pmid)
        else:
            existing = by_title.get((source.title, source.year))
        if existing is not None:
            # Already in the store: refresh the seed-carried assessment
            # metadata (RAVEN, peer-review basis, verification route) so
            # stores seeded before those fields existed catch up.
            changed = False
            for field in ("raven", "peer_reviewed_basis", "verification_route", "peer_reviewed", "module"):
                if getattr(existing, field) != getattr(source, field):
                    setattr(existing, field, getattr(source, field))
                    changed = True
            if changed:
                updated += 1
            continue
        store.add(source)
        if source.pmid:
            by_pmid[source.pmid] = source
        else:
            by_title[(source.title, source.year)] = source
        loaded += 1
    if loaded or updated:
        store.save()
    logger.info("Seeded {} new sources ({} existing updated) into {}", loaded, updated, store.path)
    return loaded


def _surname_key(source: Source) -> str:
    if not source.authors:
        return ""
    return source.authors[0].strip().split()[-1].lower()


def _short_label(source: Source) -> str:
    """'Firestein (1999)' style short label for reports."""
    if not source.authors:
        return f"({source.year})"
    surname = source.authors[0].strip().split()[-1]
    return f"{surname} ({source.year})"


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
