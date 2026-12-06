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


# -- Deduplication utilities --------------------------------------------

def normalize_pmid(pmid: str | None) -> str | None:
    """Normalize PMID: strip non-digits, return None if empty."""
    if not pmid:
        return None
    digits = "".join(ch for ch in str(pmid) if ch.isdigit())
    return digits or None


def normalize_doi(doi: str | None) -> str | None:
    """Normalize DOI: lowercase, strip common prefixes."""
    if not doi:
        return None
    doi = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
    return doi or None


def dedupe_records(
    records: list[dict],
    by_fields: tuple[str, ...] = ("pmid", "doi"),
) -> tuple[list[dict], int]:
    """Deduplicate records by normalized PMID/DOI.

    Returns (deduped_records, duplicates_removed).
    """
    seen: set[tuple[str | None, str | None]] = set()
    deduped: list[dict] = []
    duplicates = 0
    for rec in records:
        pmid_norm = normalize_pmid(rec.get("pmid"))
        doi_norm = normalize_doi(rec.get("doi"))
        key = (pmid_norm, doi_norm)
        if key in seen and key != (None, None):
            duplicates += 1
        else:
            if key != (None, None):
                seen.add(key)
            deduped.append(rec)
    return deduped, duplicates


SCREENING_SYSTEM_PROMPT = """You are a biomedical research assistant screening titles and abstracts for a systematic review on barometric pressure and inflammatory responses in rheumatic patients.

INCLUSION CRITERIA (must meet ALL):
- Human or animal study investigating barometric pressure, atmospheric pressure, weather, meteorological factors, or mechanical loading/strain/stress
- Reports on inflammatory responses, cytokines (IL-1β, IL-6, TNF-α, etc.), NF-κB, NLRP3, mechanosensitive ion channels (PIEZO1, PIEZO2, TRPV4), or rheumatic conditions (OA, RA, gout, etc.)
- Original research (clinical, experimental, observational)

EXCLUSION CRITERIA (any = exclude):
- Cold atmospheric plasma (CAP), non-thermal plasma, plasma medicine
- Non-peer-reviewed: preprints (bioRxiv, medRxiv, Research Square), conference abstracts, editorials, letters, reviews
- No barometric/weather/mechanical pressure exposure
- No inflammatory/immune/cytokine/mechanotransduction outcome
- Unrelated conditions (e.g., plasma physics, atmospheric chemistry unrelated to rheumatic disease)

Output MUST be strict JSON (no extra text):
{
  "decision": "include" | "exclude" | "review",
  "reason": "<brief reason referencing criteria>",
  "confidence": <0.0-1.0>
}

"review" = uncertain but potentially relevant (confidence < 0.8 or borderline)."""

SCREENING_USER_TEMPLATE = """Title: {title}

Abstract: {abstract}

Screen this record according to the inclusion/exclusion criteria above. Return strict JSON only."""


async def screen_record_with_llm(
    title: str,
    abstract: str,
    client: "MCCClient" = None,
) -> dict:
    """Screen a single record via LLM, returning strict JSON decision."""
    from mechanotransduction_workbench.ai.extraction import MCCClient

    if client is None:
        client = MCCClient()

    user_prompt = SCREENING_USER_TEMPLATE.format(
        title=title or "(no title)",
        abstract=abstract or "(no abstract)"
    )

    # Simple prompt object
    class Prompt:
        def __init__(self, system, user):
            self.system = system
            self.user = user

    prompt = Prompt(SCREENING_SYSTEM_PROMPT, user_prompt)

    try:
        response = await client.complete(prompt, temperature=0.0, max_tokens=256, json_mode=True)
        result = json.loads(response.strip())
        # Validate required fields
        if "decision" not in result or "reason" not in result or "confidence" not in result:
            raise ValueError("Missing required fields")
        if result["decision"] not in ("include", "exclude", "review"):
            raise ValueError("Invalid decision")
        return result
    except Exception as e:
        logger.warning(f"LLM screening failed: {e}; defaulting to review")
        return {"decision": "review", "reason": f"LLM error: {e}", "confidence": 0.0}


async def batch_screen_records(
    records: list[dict],
    batch_size: int = 10,
    delay: float = 1.0,
    client: "MCCClient" = None,
) -> list[dict]:
    """Screen multiple records in batches with rate limiting."""
    if client is None:
        from mechanotransduction_workbench.ai.extraction import MCCClient
        client = MCCClient()

    results = []
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]
        logger.info(f"Screening batch {i // batch_size + 1}: {len(batch)} records")
        for rec in batch:
            title = rec.get("title", "")
            abstract = rec.get("abstract", "")
            screen_result = await screen_record_with_llm(title, abstract, client)
            results.append({**rec, "screening": screen_result})
        if i + batch_size < len(records):
            await asyncio.sleep(delay)
    return results


async def run_prisma_dedup(
    main_only: bool = True,
) -> dict:
    """Run PubMed searches from seed_data, deduplicate, and return PRISMA counts.

    Args:
        main_only: If True, use only the 3 main PubMed strings (1A, 1B, 2).
                   If False, also include supplementary strings 3a-3c.

    Returns dict with identified_total, duplicates_removed, records_to_screen,
    plus per-search hit counts.
    """
    from mechanotransduction_workbench.ai.pubmed_client import PubMedClient

    data = json.loads(Path(SEED_PATH).read_text())

    # Select searches
    search_items = data.get("searches", [])
    if not main_only:
        search_items.extend(data.get("supplementary_searches", []))

    # Filter to PubMed only
    search_items = [s for s in search_items if s.get("database") == "PubMed" and s.get("query")]

    all_papers: list[dict] = []
    per_search_counts = {}

    async with PubMedClient() as client:
        for item in search_items:
            label = item.get("label", item.get("query", "")[:50])
            query = item["query"]
            logger.info(f"Running PRISMA search: {label}")
            try:
                papers = await client.search_and_fetch(query, max_results=item.get("hits", 2000))
                papers_dicts = [p.model_dump() for p in papers]
                per_search_counts[label] = len(papers_dicts)
                all_papers.extend(papers_dicts)
            except Exception as e:
                logger.error(f"Search '{label}' failed: {e}")
                per_search_counts[label] = 0

    # Deduplicate by PMID/DOI
    deduped, duplicates = dedupe_records(all_papers)

    return {
        "identified_total": len(all_papers),
        "duplicates_removed": duplicates,
        "records_to_screen": len(deduped),
        "per_search_counts": per_search_counts,
        "papers": deduped,
    }


# -- PRISMA 2020 flow-diagram export (compatible with https://estech.shinyapps.io/prisma_flowdiagram/) --

def build_flowdiagram_json(
    *,
    # Identification stage (pre-filled from locked seed strings)
    identification_total: int = 3570,
    identification_databases: list[dict] | None = None,
    identification_registers: list[dict] | None = None,
    # Deduplication (auto-populated from live run)
    duplicates_removed: int | None = None,
    # Screening stage (pending until run)
    screening_total: int | None = None,
    screening_excluded: int | None = None,
    screening_reasons: list[dict] | None = None,
    # Eligibility / full-text stage (pending)
    eligibility_total: int | None = None,
    eligibility_excluded: int | None = None,
    eligibility_reasons: list[dict] | None = None,
    # Cold atmospheric plasma exclusions (explicit per project rule)
    cap_exclusions: int = 0,
    cap_reasons: list[dict] | None = None,
    # Inclusion stage (pending)
    included_studies: int | None = None,
) -> dict:
    """Build JSON compatible with https://estech.shinyapps.io/prisma_flowdiagram/

    Args:
        identification_total: Pre-filled total from locked seed strings (3,570).
        identification_databases: Database search details (auto-filled from seeds).
        identification_registers: Register searches (empty for this project).
        duplicates_removed: Set from live dedup run, else None (pending).
        screening_total: Records screened (title/abstract), else None (pending).
        screening_excluded: Records excluded at screening, else None (pending).
        screening_reasons: List of {"reason": str, "count": int} for screening exclusions.
        eligibility_total: Reports sought for full text, else None (pending).
        eligibility_excluded: Full-text excluded, else None (pending).
        eligibility_reasons: List of {"reason": str, "count": int} for full-text exclusions.
        cap_exclusions: Cold atmospheric plasma exclusions (explicit per project rule).
        cap_reasons: CAP-specific exclusion reasons.
        included_studies: Final included studies, else None (pending).

    Returns dict ready for JSON serialization to load into https://estech.shinyapps.io/prisma_flowdiagram/
    """
    if identification_databases is None:
        identification_databases = [
            {
                "name": "PubMed",
                "searches": [
                    {"label": "String 1A (narrow)", "query": "(Atmospheric Pressure[Mesh] OR barometric pressure[tiab] OR atmospheric pressure[tiab] OR air pressure[tiab] OR Weather[Mesh] OR weather[tiab]) AND (Arthralgia[Mesh] OR joint pain[tiab] OR Arthritis[Mesh] OR arthritis[tiab] OR Osteoarthritis[Mesh] OR osteoarthritis[tiab] OR Arthritis, Rheumatoid[Mesh] OR rheumatoid arthritis[tiab]) AND (Inflammation[Mesh] OR inflammation[tiab] OR inflammatory[tiab] OR synovitis[tiab])", "hits": 243, "date": "2026-12-05"},
                    {"label": "String 1B (broad)", "query": "((Atmospheric Pressure[Mesh] OR barometric pressure[tiab] OR atmospheric pressure[tiab] OR air pressure[tiab] OR Weather[Mesh] OR weather[tiab]) AND (Arthralgia[Mesh] OR joint pain[tiab] OR Arthritis[Mesh] OR arthritis[tiab] OR Osteoarthritis[Mesh] OR osteoarthritis[tiab] OR Arthritis, Rheumatoid[Mesh] OR rheumatoid arthritis[tiab]) AND (Inflammation[Mesh] OR inflammation[tiab] OR inflammatory[tiab] OR synovitis[tiab]))", "hits": 1847, "date": "2026-12-05"},
                    {"label": "String 2", "query": "((Mechanotransduction, Cellular[Mesh] OR mechanotransduction[tiab] OR mechanosensing[tiab] OR mechanical stimulation[tiab] OR mechanical loading[tiab]) AND (Synoviocytes[Mesh] OR fibroblast-like synoviocyte*[tiab] OR synoviocyte*[tiab] OR synovial fibroblast*[tiab]) AND (NF-kappa B[Mesh] OR NFKB1[tiab] OR NFKB2[tiab] OR RELA[tiab] OR RELB[tiab] OR IKBKB[tiab] OR CHUK[tiab] OR NF-kappa B[tiab] OR NF-kB[tiab] OR NF-κB[tiab]) OR (IL1B[tiab] OR IL-1 beta[tiab] OR IL1B[tiab] OR interleukin-1 beta[tiab]) OR (IL6[tiab] OR IL-6[tiab] OR interleukin-6[tiab]) OR (TNFA[tiab] OR TNF alpha[tiab] OR TNF[tiab] OR tumor necrosis factor alpha[tiab]))", "hits": 419, "date": "2026-12-05"},
                    {"label": "Supplementary String 3a", "query": "(Vestibular[Mesh] OR vestibular[tiab] OR inner ear[tiab] OR otolith[tiab] OR saccule[tiab] OR utricle[tiab] OR barometric pressure[tiab] OR atmospheric pressure[tiab]) AND (Hypothalamo-Hypophyseal System[Mesh] OR HPA axis[tiab] OR HPA[tiab] OR cortisol[tiab] OR corticosterone[tiab] OR ACTH[tiab] OR corticotropin-releasing hormone[tiab] OR CRH[tiab])", "hits": 214, "date": "2026-12-05"},
                    {"label": "Supplementary String 3b", "query": "(Glucocorticoids[Mesh] OR glucocorticoid*[tiab] OR dexamethasone[tiab] OR prednisone[tiab] OR cortisol[tiab] OR corticosterone[tiab]) AND (NLRP3[tiab] OR NLR family pyrin domain containing 3[tiab] OR inflammasome[tiab] OR IL1B[tiab] OR IL-1 beta[tiab] OR interleukin-1 beta[tiab])", "hits": 28, "date": "2026-12-05"},
                    {"label": "Supplementary String 3c", "query": "(Circadian Rhythm[Mesh] OR circadian[tiab] OR clock gene*[tiab] OR BMAL1[tiab] OR ARNTL[tiab] OR CLOCK[tiab] OR PER1[tiab] OR PER2[tiab] OR CRY1[tiab] OR CRY2[tiab]) AND (Synoviocytes[Mesh] OR fibroblast-like synoviocyte*[tiab] OR synoviocyte*[tiab] OR synovial fibroblast*[tiab]) AND (FKBP5[tiab] OR FK506 binding protein 5[tiab] OR glucocorticoid receptor[tiab] OR NR3C1[tiab])", "hits": 819, "date": "2026-12-05"},
                ],
                "total": identification_total,
            },
        ]
    if identification_registers is None:
        identification_registers = []

    # Build the flow-diagram JSON structure
    flow = {
        "preIdentification": {
            "total": identification_total,
            "databases": identification_databases,
            "registers": identification_registers,
        },
        "duplicates": {
            "removed": duplicates_removed,
        },
        "screening": {
            "titleAbstract": {
                "total": screening_total,
                "excluded": screening_excluded,
                "reasons": screening_reasons or [],
            }
        },
        "eligibility": {
            "fullText": {
                "total": eligibility_total,
                "excluded": eligibility_excluded,
                "reasons": (eligibility_reasons or []) + [
                    {"reason": "Cold atmospheric plasma (CAP) / non-thermal plasma", "count": cap_exclusions}
                ] if cap_exclusions > 0 else (eligibility_reasons or []),
            }
        },
        "inclusion": {
            "studies": included_studies,
        },
    }
    return flow


def export_flowdiagram_json(
    output: Path,
    **kwargs,
) -> Path:
    """Export PRISMA flow-diagram JSON to file.

    Args:
        output: Path to write JSON file.
        **kwargs: Passed to build_flowdiagram_json().

    Returns the output Path.
    """
    flow = build_flowdiagram_json(**kwargs)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(flow, indent=2))
    logger.info(f"Exported PRISMA flow-diagram JSON to {output}")
    return output
