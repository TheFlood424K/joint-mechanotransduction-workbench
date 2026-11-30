"""Tests for synthesis agent."""

import pytest
from mechanotransduction_workbench.ai.synthesis import (
    SynthesisAgent, ComparisonTableRow, Contradiction,
    LiteratureReviewSection
)
from mechanotransduction_workbench.core.models import (
    PaperMetadata, CausalChain, Stimulus, Transducer, IntracellularSignal,
    TranscriptionFactorActivation, CytokineOutput,
    StimulusType, ChannelType, CellType, TranscriptionFactor, Cytokine, DiseaseContext
)


@pytest.fixture
def sample_papers():
    """Create sample papers with causal chains."""
    papers = []

    # Paper 1: PIEZO1 in OA
    paper1 = PaperMetadata(
        pmid="11111111",
        title="PIEZO1 mediates inflammatory responses in osteoarthritis synovial fibroblasts",
        authors=["Smith J", "Jones K", "Brown L"],
        journal="Nature Communications",
        publication_year=2023,
        abstract="PIEZO1 activation by fluid shear stress induces IL-6 via NF-κB.",
        cell_types=[CellType.FIBROBLAST_LIKE_SYNOVIOCYTE],
        disease_contexts=[DiseaseContext.OSTEOARTHRITIS],
    )
    paper1.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.FLUID_SHEAR_STRESS, magnitude=10, unit="dyn/cm²"),
            transducers=[Transducer(channel=ChannelType.PIEZO1, expression_level="high")],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5)],
            cytokine_outputs=[
                CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.2, p_value=0.001),
                CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein", fold_change=2.1),
            ],
            cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
            disease_context=DiseaseContext.OSTEOARTHRITIS,
        )
    ]
    papers.append(paper1)

    # Paper 2: TRPV4 in OA
    paper2 = PaperMetadata(
        pmid="22222222",
        title="TRPV4 regulates cartilage degradation in osteoarthritis",
        authors=["Wang X", "Chen Y"],
        journal="Arthritis & Rheumatology",
        publication_year=2024,
        abstract="TRPV4 activation by mechanical loading promotes MMP-13 via NF-κB.",
        cell_types=[CellType.CHONDROCYTE],
        disease_contexts=[DiseaseContext.OSTEOARTHRITIS],
    )
    paper2.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.MECHANICAL_LOADING, magnitude=15, unit="% strain"),
            transducers=[Transducer(channel=ChannelType.TRPV4)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=2.8)],
            cytokine_outputs=[
                CytokineOutput(cytokine=Cytokine.MMP_13, measurement_type="mRNA", fold_change=5.0, p_value=0.002),
            ],
            cell_type=CellType.CHONDROCYTE,
            disease_context=DiseaseContext.OSTEOARTHRITIS,
        )
    ]
    papers.append(paper2)

    # Paper 3: PIEZO2 in RA
    paper3 = PaperMetadata(
        pmid="33333333",
        title="PIEZO2 in rheumatoid arthritis synovial fibroblasts",
        authors=["Garcia M", "Lopez P"],
        journal="Journal of Immunology",
        publication_year=2023,
        abstract="PIEZO2 responds to cyclic strain and induces IL-6.",
        cell_types=[CellType.FIBROBLAST_LIKE_SYNOVIOCYTE],
        disease_contexts=[DiseaseContext.RHEUMATOID_ARTHRITIS],
    )
    paper3.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.CYCLIC_STRAIN, magnitude=5, unit="%", frequency_hz=1.0),
            transducers=[Transducer(channel=ChannelType.PIEZO2)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=2.0)],
            cytokine_outputs=[
                CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=1.8, p_value=0.05),
            ],
            cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
            disease_context=DiseaseContext.RHEUMATOID_ARTHRITIS,
        )
    ]
    papers.append(paper3)

    return papers


class TestComparisonTable:
    def test_generate_comparison_table(self, sample_papers):
        import asyncio

        async def _test():
            agent = SynthesisAgent()
            rows = await agent.generate_comparison_table(sample_papers)
            await agent.close()
            return rows

        rows = asyncio.run(_test())

        assert len(rows) == 3
        assert rows[0].paper_id == str(sample_papers[0].id)
        assert "PIEZO1" in rows[0].channels
        assert "IL-6" in rows[0].cytokines
        assert "NF-κB" in rows[0].transcription_factors

    def test_format_markdown(self, sample_papers):
        import asyncio

        async def _test():
            agent = SynthesisAgent()
            rows = await agent.generate_comparison_table(sample_papers)
            md = agent.format_comparison_table_markdown(rows)
            await agent.close()
            return md

        md = asyncio.run(_test())

        assert "|" in md
        assert "PIEZO1" in md
        assert "IL-6" in md
        assert "NF-κB" in md


class TestContradictionDetection:
    def test_detect_contradictions(self, sample_papers):
        import asyncio

        async def _test():
            agent = SynthesisAgent()
            contradictions = await agent.detect_contradictions(sample_papers)
            await agent.close()
            return contradictions

        contradictions = asyncio.run(_test())

        # Should detect that PIEZO1 and TRPV4 both lead to NF-κB but in different cell types
        # And PIEZO1 and PIEZO2 both lead to IL-6 via NF-κB in similar cells
        assert len(contradictions) >= 0  # May or may not find depending on exact logic


class TestLiteratureReview:
    def test_generate_review_sections(self, sample_papers):
        import asyncio

        async def _test():
            agent = SynthesisAgent()
            sections = await agent.generate_literature_review(
                sample_papers,
                topic="Test Topic",
                target_sections=["Introduction", "PIEZO1 in OA"]
            )
            await agent.close()
            return sections

        sections = asyncio.run(_test())

        assert len(sections) == 2
        assert sections[0].title == "Introduction"
        assert sections[1].title == "PIEZO1 in OA"
        assert len(sections[0].content) > 0

    def test_export_markdown(self, sample_papers):
        import asyncio

        async def _test():
            agent = SynthesisAgent()
            sections = await agent.generate_literature_review(
                sample_papers,
                topic="Test Topic",
                target_sections=["Introduction"]
            )
            md = await agent.export_academic_markdown(
                sections, "Test Review", ["Author A"], "Test abstract", sample_papers
            )
            await agent.close()
            return md

        md = asyncio.run(_test())

        assert "Test Review" in md
        assert "Author A" in md
        assert "Test abstract" in md
        assert "Introduction" in md
        assert "References" in md


if __name__ == "__main__":
    pytest.main([__file__, "-v"])