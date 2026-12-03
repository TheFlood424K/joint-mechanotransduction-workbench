"""AMP single-cell atlas read-outs for the BIOL-240 honors project.

Pure record of the sensor-gene expression values read from the two AMP
(Accelerating Medicines Partnership) RA synovium atlases on Dec 2, 2026
(Honors Packet 3, ``honors-atlas-panel-packet.md`` in the project files):

- Phase 2 (Zhang et al. 2023, Nature): read from the ARK Portal browser
  (immunogenomics.io/ampra2); values are the portal Gene Table averages,
  mean (log2CPM) / % of cells expressing.
- Phase 1 (Zhang et al. 2019, Nature Immunology): read from the Broad
  Single Cell Portal study SCP279 dot-plot exports; values are
  mean expression / % expressing. RA only - the portal exposes no
  disease grouping, so no OA values could be read; the RA-vs-OA split
  sits in the processed files behind ImmPort registration (SDY998).

Expression shows a sensor is present in a cell type; it does not show
the channel responds to any stimulus. Presence is not response.
"""

from __future__ import annotations

ATLAS_GENES: list[str] = ["PIEZO1", "TRPV4", "YAP1", "WWTR1"]

# ---------------------------------------------------------------------------
# AMP Phase 2 (Zhang 2023): >314,000 synovial cells, 79 donors.
# Stromal compartment 79,555 cells (clusters F-0..F-8 + Mu-0);
# myeloid compartment 76,181 cells (clusters M-0..M-14).
# Per gene: compartment-level % expressing, plus the cluster values that
# were read. A cluster entry carries "mean" (log2CPM) and/or "pct"
# (% expressing); some read-outs were percentages only.
# ---------------------------------------------------------------------------

PHASE2_ATLAS: dict = {
    "study": "AMP Phase 2 (Zhang et al. 2023, Nature)",
    "source": "ARK Portal browser (immunogenomics.io/ampra2), Gene Table averages, read 2026-12-02",
    "cells": 314000,
    "donors": 79,
    "value_format": "mean (log2CPM) / % of cells expressing",
    "compartments": {"stromal": 79555, "myeloid": 76181},
    "genes": {
        "PIEZO1": {
            "pct_expressing": {"stromal": 31.9, "myeloid": 31.3},
            "clusters": [
                {"cluster": "F-0", "label": "lining fibroblasts", "mean": 0.32, "pct": 47.8},
                {"cluster": "F-1", "label": "lining fibroblasts", "mean": 0.26, "pct": 47.7},
                {"cluster": "F-4", "label": "lining fibroblasts", "mean": 0.24, "pct": 42.0},
                {"cluster": "M-11", "label": "myeloid", "mean": 0.31, "pct": 43.7},
                {"cluster": "M-3", "label": "myeloid", "mean": 0.21, "pct": 41.5},
                {"cluster": "M-12", "label": "myeloid", "mean": 0.19, "pct": 38.6},
            ],
            "note": "Highest in lining fibroblasts (F-0/F-1/F-4) and in myeloid clusters M-11/M-3/M-12",
        },
        "TRPV4": {
            "pct_expressing": {"stromal": 2.1, "myeloid": 2.4},
            "clusters": [
                {"cluster": "F-4", "label": "lining fibroblasts", "pct": 5.0},
                {"cluster": "M-0..M-3", "label": "MERTK+ macrophage states", "pct_range": [3.5, 4.3]},
            ],
            "note": (
                "Rare in synovium. One cluster (M-13) displayed blank in the tool - "
                "recorded as displayed, not as zero"
            ),
        },
        "YAP1": {
            "pct_expressing": {"stromal": 40.4, "myeloid": 0.9},
            "clusters": [],
            "note": "Strongly stromal: a fibroblast gene in this tissue",
        },
        "WWTR1": {
            "pct_expressing": {"stromal": 52.6, "myeloid": 1.8},
            "clusters": [
                {"cluster": "F-3", "label": "POSTN+ fibroblasts", "mean": 0.57, "pct": 67.7},
                {"cluster": "F-5", "label": "CD74-hi fibroblasts", "mean": 0.51, "pct": 65.8},
            ],
            "note": "Strongly stromal: a fibroblast gene in this tissue",
        },
    },
}

# ---------------------------------------------------------------------------
# AMP Phase 1 (Zhang 2019): Broad Single Cell Portal SCP279,
# "t-SNE coordinates RA" clustering, 5,265 cells, RA only.
# Fibroblast values are per-cluster; the other lineages were read as
# maxima / summaries and are recorded as such.
# ---------------------------------------------------------------------------

PHASE1_ATLAS: dict = {
    "study": "AMP Phase 1 (Zhang et al. 2019, Nature Immunology)",
    "source": "Broad Single Cell Portal SCP279 dot-plot exports, read 2026-12-02",
    "cells": 5265,
    "donors": None,
    "value_format": "mean expression / % expressing",
    "disease_groups": ["RA"],
    "cluster_sizes": {
        "SC-F1": 484,
        "SC-F2": 719,
        "SC-F3": 228,
        "SC-F4": 413,
        "SC-M1": 349,
        "SC-M2": 237,
        "SC-M3": 93,
        "SC-M4": 71,
        "SC-B1": 219,
        "SC-B2": 181,
        "SC-B3": 156,
        "SC-B4": 107,
        "SC-T1": 249,
        "SC-T2": 501,
        "SC-T3": 320,
        "SC-T4": 254,
        "SC-T5": 214,
        "SC-T6": 200,
    },
    "fibroblasts": {
        "PIEZO1": [
            {"cluster": "SC-F1", "mean": 1.08, "pct": 15.7},
            {"cluster": "SC-F2", "mean": 2.11, "pct": 33.9},
            {"cluster": "SC-F3", "mean": 2.05, "pct": 32.5},
            {"cluster": "SC-F4", "mean": 3.37, "pct": 51.8},
        ],
        "TRPV4": [
            {"cluster": "SC-F2", "mean": 0.36, "pct": 6.1, "note": "maximum; other fibroblast clusters low"},
        ],
        "YAP1": [
            {"cluster": "SC-F1", "mean": 2.75, "pct": 39.1},
            {"cluster": "SC-F3", "mean": 4.36, "pct": 64.5},
        ],
        "WWTR1": [
            {"cluster": "SC-F1", "mean": 4.63, "pct": 61.4},
            {"cluster": "SC-F2", "mean": 5.96, "pct": 80.8},
            {"cluster": "SC-F3", "mean": 5.61, "pct": 74.6},
            {"cluster": "SC-F4", "mean": 4.91, "pct": 70.7},
        ],
    },
    "lineage_summaries": {
        "monocytes": {
            "clusters": ["SC-M1", "SC-M2", "SC-M3", "SC-M4"],
            "PIEZO1": {"max_cluster": "SC-M2", "mean": 1.74, "pct": 26.2},
            "TRPV4": {"max_mean": 0.24, "max_pct": 3.2},
            "YAP1": {"max_mean": 0.08, "max_pct": 1.3, "note": "approximately zero"},
            "WWTR1": {"max_mean": 0.22, "max_pct": 3.4},
        },
        "b_cells": {
            "clusters": ["SC-B1", "SC-B2", "SC-B3", "SC-B4"],
            "PIEZO1": [
                {"cluster": "SC-B3", "mean": 2.34, "pct": 31.3},
                {"cluster": "SC-B4", "mean": 2.25, "pct": 32.1},
            ],
            "TRPV4": {"all_zero": True},
            "YAP1": {"note": "approximately zero"},
            "WWTR1": {"note": "approximately zero"},
        },
        "t_cells": {
            "clusters": ["SC-T1", "SC-T2", "SC-T3", "SC-T4", "SC-T5", "SC-T6"],
            "PIEZO1": [
                {"cluster": "SC-T2", "mean": 2.60, "pct": 33.3},
                {"cluster": "SC-T6", "mean": 2.16, "pct": 29.1},
            ],
            "TRPV4": {"all_zero": True},
            "YAP1": {"note": "approximately zero"},
            "WWTR1": {"note": "approximately zero"},
        },
    },
    "caveats": [
        "RA only: the portal exposes no disease grouping, so no OA values could be read from any browser",
        "A 19th cluster (SC-E1, 270 cells) has no column in the dot plot",
        "The RA-vs-OA split sits in the processed files behind ImmPort registration (study SDY998)",
    ],
}

# Joint read-out of the two phases (Packet 3, section 3): findings only.
ATLAS_FINDINGS: list[str] = [
    (
        "PIEZO1 is broadly expressed and peaks in fibroblasts in both cohorts: "
        "Phase 2 lining fibroblasts F-0 reach 47.8% expressing, Phase 1 SC-F4 "
        "reaches 3.37 mean / 51.8% - the sensor is present in the cells the "
        "hypothesis needs"
    ),
    (
        "YAP1 and WWTR1 (TAZ) are fibroblast-restricted in both cohorts "
        "(Phase 2: 40.4% / 52.6% of stromal cells vs 0.9% / 1.8% of myeloid; "
        "approximately zero in Phase 1 monocytes, B cells and T cells)"
    ),
    (
        "TRPV4 is very low everywhere in synovium in both cohorts (Phase 2: "
        "2.1% stromal, 2.4% myeloid) - a weak candidate at tissue level"
    ),
    (
        "Expression is presence, not response: no atlas value shows these "
        "channels responding to weather-scale pressure changes"
    ),
]


def phase2_cluster(gene: str, cluster: str) -> dict:
    """Return the Phase 2 cluster entry for ``gene`` / ``cluster``."""
    for entry in PHASE2_ATLAS["genes"][gene]["clusters"]:
        if entry["cluster"] == cluster:
            return entry
    raise KeyError(f"{gene} / {cluster}")


def phase1_fibroblast(gene: str, cluster: str) -> dict:
    """Return the Phase 1 fibroblast entry for ``gene`` / ``cluster``."""
    for entry in PHASE1_ATLAS["fibroblasts"][gene]:
        if entry["cluster"] == cluster:
            return entry
    raise KeyError(f"{gene} / {cluster}")


def atlas_summary() -> dict:
    """Headline atlas numbers, for display and tests."""
    p2_piezo1 = PHASE2_ATLAS["genes"]["PIEZO1"]
    p1_fibro = PHASE1_ATLAS["fibroblasts"]
    return {
        "genes": list(ATLAS_GENES),
        "phase2_cells": PHASE2_ATLAS["cells"],
        "phase2_donors": PHASE2_ATLAS["donors"],
        "phase1_cells": PHASE1_ATLAS["cells"],
        "phase2_piezo1_pct": dict(p2_piezo1["pct_expressing"]),
        "phase2_piezo1_top_cluster": max(p2_piezo1["clusters"], key=lambda e: e.get("pct", 0))["cluster"],
        "phase2_piezo1_top_pct": max(e.get("pct", 0) for e in p2_piezo1["clusters"]),
        "phase2_trpv4_pct": dict(PHASE2_ATLAS["genes"]["TRPV4"]["pct_expressing"]),
        "phase2_yap1_pct": dict(PHASE2_ATLAS["genes"]["YAP1"]["pct_expressing"]),
        "phase2_wwtr1_pct": dict(PHASE2_ATLAS["genes"]["WWTR1"]["pct_expressing"]),
        "phase1_piezo1_top_cluster": max(p1_fibro["PIEZO1"], key=lambda e: e["pct"])["cluster"],
        "phase1_piezo1_top": max(p1_fibro["PIEZO1"], key=lambda e: e["pct"]),
        "phase1_wwtr1_max_pct": max(e["pct"] for e in p1_fibro["WWTR1"]),
    }
