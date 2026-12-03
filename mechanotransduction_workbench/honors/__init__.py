"""Honors project modules for the BIOL-240 contract deliverables.

Added 2026-11-30: PRISMA 2020 tracking, GEO cytokine expression, STRING /
Enrichr pathway clients, the source manager, the APA paper scaffold, and
the contract checklist. Added 2026-12-03: the physics module (pressure
dose ladder, measured constants, mechanosensor pharmacology, treatment
probes, model predictions) and the atlas module (AMP Phase 1 + Phase 2
single-cell sensor read-outs). These produce the analysis artifacts for the
honors paper; the paper's analysis choices, argument, and words remain
the author's own.
"""

from mechanotransduction_workbench.honors.atlas import (
    PHASE1_ATLAS,
    PHASE2_ATLAS,
    atlas_summary,
)
from mechanotransduction_workbench.honors.checklist import contract_checklist
from mechanotransduction_workbench.honors.physics import (
    DOSE_LADDER,
    MODEL_PREDICTIONS,
    PHARMACOLOGY,
    PHYSICS_CONSTANTS,
    PIEZO1_EXPRESSION_EXPLANATIONS,
    TREATMENTS,
    physics_summary,
)
from mechanotransduction_workbench.honors.prisma import (
    PrismaStore,
    ScreeningRecord,
    SearchRecord,
    load_seed,
)
from mechanotransduction_workbench.honors.scaffold import paper_scaffold, scaffold_markdown
from mechanotransduction_workbench.honors.sources import (
    Source,
    SourceStore,
    apa_reference,
)

__all__ = [
    "DOSE_LADDER",
    "MODEL_PREDICTIONS",
    "PHARMACOLOGY",
    "PHASE1_ATLAS",
    "PHASE2_ATLAS",
    "PHYSICS_CONSTANTS",
    "PIEZO1_EXPRESSION_EXPLANATIONS",
    "TREATMENTS",
    "PrismaStore",
    "ScreeningRecord",
    "SearchRecord",
    "Source",
    "SourceStore",
    "apa_reference",
    "atlas_summary",
    "contract_checklist",
    "load_seed",
    "paper_scaffold",
    "physics_summary",
    "scaffold_markdown",
]
