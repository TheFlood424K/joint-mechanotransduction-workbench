"""Contract checklist for the BIOL-240 honors project.

Pure evaluation of the contract requirements against a plain ``state``
dict assembled from the honors stores and artifacts, e.g.::

    state = {
        "sources_total": 31,
        "peer_reviewed_pct": 74.2,
        "searches_recorded": 4,
        "screening_records": 120,
        "flow_counts": {...} or None,
        "cytokine_table": True,
        "string_network": True,
        "enrichr_enrichment": False,
        "scaffold": True,
    }
"""

from __future__ import annotations


def _item(requirement: str, artifact: str, done: bool, detail: str) -> dict:
    return {
        "requirement": requirement,
        "artifact": artifact,
        "done": bool(done),
        "detail": detail,
    }


def contract_checklist(state: dict) -> list[dict]:
    """Evaluate each contract requirement; returns one dict per item."""
    items: list[dict] = []

    total = int(state.get("sources_total", 0))
    items.append(
        _item(
            "At least 30 sources",
            "Source manager bibliography",
            total >= 30,
            f"{total} sources recorded (need 30)",
        )
    )

    pct: float | None = state.get("peer_reviewed_pct")
    pct_text = f"{pct:.1f}%" if pct is not None else "n/a"
    items.append(
        _item(
            "At least 70% of sources peer-reviewed",
            "Source manager bibliography",
            pct is not None and pct >= 70.0,
            f"{pct_text} peer-reviewed (need >= 70%)",
        )
    )

    searches = int(state.get("searches_recorded", 0))
    items.append(
        _item(
            "PRISMA database searches recorded",
            "PRISMA store (searches)",
            searches > 0,
            f"{searches} searches recorded",
        )
    )

    screening = int(state.get("screening_records", 0))
    items.append(
        _item(
            "Screening started (records with decisions)",
            "PRISMA store (screening records)",
            screening > 0,
            f"{screening} screening records",
        )
    )

    flow = state.get("flow_counts")
    items.append(
        _item(
            "PRISMA flow counts available",
            "PRISMA flow diagram",
            bool(flow),
            (
                f"Included: {flow.get('studies_included', 0)} of "
                f"{flow.get('identified', 0)} identified"
                if flow
                else "No flow counts computed yet"
            ),
        )
    )

    items.append(
        _item(
            "GEO cytokine table produced (IL1B, IL6, TNF)",
            "GEO cytokine table (GSE55235)",
            bool(state.get("cytokine_table")),
            "Cytokine table generated" if state.get("cytokine_table") else "Not yet generated",
        )
    )

    items.append(
        _item(
            "STRING network retrieved",
            "STRING network figure data",
            bool(state.get("string_network")),
            "Network retrieved" if state.get("string_network") else "Not yet retrieved",
        )
    )

    items.append(
        _item(
            "Enrichr enrichment retrieved",
            "Enrichr enrichment table",
            bool(state.get("enrichr_enrichment")),
            "Enrichment retrieved" if state.get("enrichr_enrichment") else "Not yet retrieved",
        )
    )

    items.append(
        _item(
            "APA paper scaffold generated",
            "Paper scaffold outline",
            bool(state.get("scaffold")),
            "Scaffold generated" if state.get("scaffold") else "Not yet generated",
        )
    )

    # Optional item: present only when the caller supplies the recorded
    # literature gap assessment (seed_data.json, from the Dec 2, 2026
    # literature addendum). Purely factual findings - the verdict, the
    # correction to the packet, and the pressure-scale floors.
    gap = state.get("gap_assessment")
    if gap:
        items.append(
            _item(
                "Literature gap assessment recorded",
                "Honors literature addendum (2026-12-02)",
                True,
                gap.get("checklist_detail") or gap.get("verdict", ""),
            )
        )

    return items
