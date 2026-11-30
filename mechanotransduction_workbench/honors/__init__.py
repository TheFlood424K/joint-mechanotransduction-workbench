"""Honors project modules for the BIOL-240 contract deliverables.

Added 2026-11-30: PRISMA 2020 tracking, GEO cytokine expression, STRING /
Enrichr pathway clients, the source manager, the APA paper scaffold, and
the contract checklist. These produce the analysis artifacts for the
honors paper; the paper's analysis choices, argument, and words remain
the author's own.
"""

from mechanotransduction_workbench.honors.checklist import contract_checklist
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
    "PrismaStore",
    "ScreeningRecord",
    "SearchRecord",
    "Source",
    "SourceStore",
    "apa_reference",
    "contract_checklist",
    "load_seed",
    "paper_scaffold",
    "scaffold_markdown",
]
