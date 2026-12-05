"""PRISMA 2020 tracking for the BIOL-240 honors systematic review.

Stores database searches and screening decisions in a small JSON file and
computes the PRISMA 2020 flow counts (identification -> screening ->
inclusion) from them. The store is deliberately plain JSON so the numbers
behind the flow diagram can be inspected and hand-checked.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Literal

from loguru import logger
from pydantic import BaseModel, Field

DEFAULT_PRISMA_PATH = Path("data/honors/prisma.json")
SEED_PATH = Path(__file__).with_name("seed_data.json")

ScreeningDecision = Literal["undecided", "include", "exclude", "duplicate"]
FullTextDecision = Literal["not_assessed", "include", "exclude"]


class SearchRecord(BaseModel):
    """One database search exactly as run."""

    database: str = Field(..., description="Database searched, e.g. PubMed or Scopus")
    query: str = Field(..., description="Search string exactly as run")
    date_run: date = Field(..., description="Date the search was run")
    hits: int | None = Field(None, description="Records returned; null if not yet run")
    label: str = Field("", description="Short human label for the search")


class ScreeningRecord(BaseModel):
    """Screening decisions for a single record."""

    record_id: str = Field(..., description="Record identifier (PMID, DOI, or local id)")
    title: str = ""
    screening_decision: ScreeningDecision = "undecided"
    fulltext_decision: FullTextDecision = "not_assessed"
    exclusion_reason: str | None = None


class PrismaStore:
    """JSON-backed store of searches and screening records."""

    def __init__(self, path: Path | str = DEFAULT_PRISMA_PATH):
        self.path = Path(path)
        self.searches: list[SearchRecord] = []
        self.records: list[ScreeningRecord] = []
        if self.path.exists():
            self._load()

    # -- persistence -----------------------------------------------------
    def _load(self) -> None:
        data = json.loads(self.path.read_text())
        self.searches = [SearchRecord(**s) for s in data.get("searches", [])]
        self.records = [ScreeningRecord(**r) for r in data.get("records", [])]
        logger.debug(
            "Loaded PRISMA store {}: {} searches, {} records",
            self.path,
            len(self.searches),
            len(self.records),
        )

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "searches": [s.model_dump(mode="json") for s in self.searches],
            "records": [r.model_dump(mode="json") for r in self.records],
        }
        self.path.write_text(json.dumps(payload, indent=2))
        logger.debug("Saved PRISMA store to {}", self.path)

    # -- mutation --------------------------------------------------------
    def add_search(self, search: SearchRecord) -> None:
        self.searches.append(search)

    def add_record(self, record: ScreeningRecord) -> None:
        self.records.append(record)

    # -- PRISMA 2020 flow --------------------------------------------------
    def flow_counts(self) -> dict:
        """Compute the PRISMA 2020 flow counts from the stored data.

        Identification comes from the search hit counts; the screening and
        inclusion stages come from the per-record decisions. Full-text
        exclusion reasons are tallied into ``exclusion_reasons``.
        """
        identified = sum(s.hits or 0 for s in self.searches)
        duplicates = sum(1 for r in self.records if r.screening_decision == "duplicate")
        screened = sum(
            1 for r in self.records if r.screening_decision in ("include", "exclude")
        )
        excluded_screening = sum(
            1 for r in self.records if r.screening_decision == "exclude"
        )
        sought = sum(1 for r in self.records if r.screening_decision == "include")
        assessed = sum(
            1 for r in self.records if r.fulltext_decision in ("include", "exclude")
        )
        excluded_fulltext = [
            r for r in self.records if r.fulltext_decision == "exclude"
        ]
        reasons = Counter(
            r.exclusion_reason or "No reason recorded" for r in excluded_fulltext
        )
        included = sum(1 for r in self.records if r.fulltext_decision == "include")
        return {
            "identified": identified,
            "duplicates_removed": duplicates,
            "records_screened": screened,
            "records_excluded_screening": excluded_screening,
            "reports_sought": sought,
            "reports_not_retrieved": max(sought - assessed, 0),
            "reports_assessed": assessed,
            "reports_excluded_fulltext": len(excluded_fulltext),
            "exclusion_reasons": dict(reasons),
            "studies_included": included,
        }

    def flow_diagram_data(self) -> dict:
        """Structured flow data: the counts plus ordered diagram boxes."""
        counts = self.flow_counts()
        boxes = [
            {
                "stage": "identification",
                "label": "Records identified from databases",
                "count": counts["identified"],
            },
            {
                "stage": "identification",
                "label": "Duplicate records removed",
                "count": counts["duplicates_removed"],
            },
            {
                "stage": "screening",
                "label": "Records screened (title/abstract)",
                "count": counts["records_screened"],
            },
            {
                "stage": "screening",
                "label": "Records excluded at screening",
                "count": counts["records_excluded_screening"],
            },
            {
                "stage": "screening",
                "label": "Reports sought for retrieval",
                "count": counts["reports_sought"],
            },
            {
                "stage": "screening",
                "label": "Reports not retrieved",
                "count": counts["reports_not_retrieved"],
            },
            {
                "stage": "eligibility",
                "label": "Reports assessed for eligibility",
                "count": counts["reports_assessed"],
            },
            {
                "stage": "eligibility",
                "label": "Reports excluded at full text",
                "count": counts["reports_excluded_fulltext"],
                "reasons": counts["exclusion_reasons"],
            },
            {
                "stage": "inclusion",
                "label": "Studies included in review",
                "count": counts["studies_included"],
            },
        ]
        return {"counts": counts, "boxes": boxes}

    def render_flow_text(self) -> str:
        """Render the flow as a simple top-to-bottom text diagram."""
        lines: list[str] = []
        for box in self.flow_diagram_data()["boxes"]:
            label = f"{box['label']}: {box['count']}"
            if box.get("reasons"):
                detail = ", ".join(
                    f"{reason} ({n})" for reason, n in box["reasons"].items()
                )
                label += f" [{detail}]"
            lines.append(f"[{box['stage'].upper()}] {label}")
            lines.append("    |")
        if lines:
            lines.pop()  # drop trailing connector
        return "\n".join(lines)

    def render_flow_svg(self, width: int = 560, box_height: int = 44) -> str:
        """Render the flow as a minimal standalone SVG of stacked boxes."""
        boxes = self.flow_diagram_data()["boxes"]
        gap = 18
        height = len(boxes) * (box_height + gap) + gap
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
        ]
        y = gap
        for box in boxes:
            text = f"{box['label']}: {box['count']}"
            parts.append(
                f'<rect x="30" y="{y}" width="{width - 60}" height="{box_height}" '
                'fill="white" stroke="black"/>'
            )
            parts.append(
                f'<text x="{width // 2}" y="{y + box_height // 2 + 5}" '
                f'text-anchor="middle" font-family="sans-serif" font-size="13">'
                f"{text}</text>"
            )
            next_y = y + box_height + gap
            if box is not boxes[-1]:
                mid = width // 2
                parts.append(
                    f'<line x1="{mid}" y1="{y + box_height}" x2="{mid}" y2="{next_y}" '
                    'stroke="black"/>'
                )
            y = next_y
        parts.append("</svg>")
        return "\n".join(parts)


def load_seed(store: PrismaStore, seed_path: Path | str = SEED_PATH) -> int:
    """Load the seed searches (seed_data.json) into a store.

    Returns the number of searches loaded. Existing searches with the same
    database, query, and date are skipped so seeding is idempotent.
    """
    data = json.loads(Path(seed_path).read_text())
    existing = {(s.database, s.query, s.date_run) for s in store.searches}
    loaded = 0
    for item in data.get("searches", []):
        record = SearchRecord(**item)
        if (record.database, record.query, record.date_run) not in existing:
            store.add_search(record)
            loaded += 1
    if loaded:
        store.save()
    logger.info("Seeded {} PRISMA searches into {}", loaded, store.path)
    return loaded


def load_seed_supplementary(store: PrismaStore, seed_path: Path | str = SEED_PATH) -> int:
    """Load the supplementary searches (seed_data.json) into a store.

    The supplementary strings 3a-3c (run 2026-12-05) cover the mechanism
    sections 5-7 and carry their OWN PRISMA funnel counts, separate from
    the main Strings 1-2 funnel (identified = 2,157). Load them into a
    separate store so the two funnels are never summed together.

    Returns the number of searches loaded. Idempotent, like load_seed.
    """
    data = json.loads(Path(seed_path).read_text())
    existing = {(s.database, s.query, s.date_run) for s in store.searches}
    loaded = 0
    for item in data.get("supplementary_searches", []):
        record = SearchRecord(**item)
        if (record.database, record.query, record.date_run) not in existing:
            store.add_search(record)
            loaded += 1
    if loaded:
        store.save()
    logger.info("Seeded {} supplementary PRISMA searches into {}", loaded, store.path)
    return loaded
