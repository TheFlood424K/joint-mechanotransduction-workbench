"""Tests for Phase 2 features: channel expression profiles, differential expression, Section 1 structure."""

import pytest
import asyncio
from datetime import datetime
from mechanotransduction_workbench.ai.extraction import (
    extract_channel_expression,
    parse_expression_response,
    extract_all_channel_profiles,
    extract_channel_profiles_batch,
    ExpressionDataPoint,
    ChannelExpressionProfile,
    EXPRESSION_PROFILE_CHANNELS,
)
from mechanotransduction_workbench.ai.structure import (
    Section1DraftBuilder,
    build_section1_structure,
    build_section1_markdown,
    DraftStructure,
    SectionOutline,
    TopicCoverage,
)
from mechanotransduction_workbench.ai.hif_isolation import (
    HIFIsolationCalculator,
    IsolationResult,
    RegulationType,
    RegulationComponent,
    isolate_from_chain,
    isolate_from_chains,
    compute_pressure_pain_index,
)
from mechanotransduction_workbench.ai.pathway_tracer import (
    MechanotransductionPathway, PressurePathwayTracer,
    trace_pressure_pathway, PathwayTrace, TraceResult,
    ComponentType, PathwayComponent, PathwayEdge,
    PRESSURE_PATHWAY_TARGETS, PRESSURE_CYTOKINE_TARGETS,
)
from mechanotransduction_workbench.core.models import (
    PaperMetadata, CausalChain, Stimulus, Transducer, IntracellularSignal,
    TranscriptionFactorActivation, CytokineOutput,
    StimulusType, ChannelType, CellType, TranscriptionFactor, Cytokine, DiseaseContext
)


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_papers():
    """Create sample papers with causal chains for testing."""
    papers = []

    # Paper 1: PIEZO1 in OA
    paper1 = PaperMetadata(
        pmid="11111111",
        title="PIEZO1 mediates inflammatory responses in osteoarthritis synovial fibroblasts",
        authors=["Smith J", "Jones K", "Brown L"],
        journal="Nature Communications",
        publication_year=2023,
        abstract="PIEZO1 activation by fluid shear stress induces IL-6 via NF-κB in OA.",
        cell_types=[CellType.FIBROBLAST_LIKE_SYNOVIOCYTE],
        disease_contexts=[DiseaseContext.OSTEOARTHRITIS],
        keywords=["PIEZO1", "osteoarthritis", "mechanotransduction", "synovium"],
    )
    paper1.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.FLUID_SHEAR_STRESS, magnitude=10, unit="dyn/cm²"),
            transducers=[Transducer(channel=ChannelType.PIEZO1, expression_level="high", pharmacological_modulation="Yoda1")],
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
        keywords=["TRPV4", "osteoarthritis", "cartilage", "mechanical loading"],
    )
    paper2.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.MECHANICAL_LOADING, magnitude=15, unit="% strain"),
            transducers=[Transducer(channel=ChannelType.TRPV4, expression_level="upregulated")],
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
        abstract="PIEZO2 responds to cyclic strain and induces IL-6 in RA.",
        cell_types=[CellType.FIBROBLAST_LIKE_SYNOVIOCYTE],
        disease_contexts=[DiseaseContext.RHEUMATOID_ARTHRITIS],
        keywords=["PIEZO2", "rheumatoid arthritis", "cyclic strain", "IL-6"],
    )
    paper3.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.CYCLIC_STRAIN, magnitude=5, unit="%", frequency_hz=1.0),
            transducers=[Transducer(channel=ChannelType.PIEZO2, expression_level="induced")],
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

    # Paper 4: Healthy control
    paper4 = PaperMetadata(
        pmid="44444444",
        title="Baseline expression of mechanosensitive channels in healthy human synovium",
        authors=["Anderson K", "Taylor R"],
        journal="Journal of Orthopaedic Research",
        publication_year=2022,
        abstract="PIEZO1, PIEZO2, and TRPV4 expression levels in healthy synovial tissue.",
        cell_types=[CellType.FIBROBLAST_LIKE_SYNOVIOCYTE, CellType.CHONDROCYTE],
        disease_contexts=[DiseaseContext.HEALTHY],
        keywords=["healthy", "baseline", "PIEZO1", "PIEZO2", "TRPV4"],
    )
    paper4.causal_chains = [
        CausalChain(
            stimulus=Stimulus(type=StimulusType.MECHANICAL_LOADING, magnitude=1, unit="% strain"),
            transducers=[
                Transducer(channel=ChannelType.PIEZO1, expression_level="normal"),
                Transducer(channel=ChannelType.PIEZO2, expression_level="normal"),
                Transducer(channel=ChannelType.TRPV4, expression_level="normal"),
            ],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=1.0)],
            cytokine_outputs=[
                CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=1.0),
                CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein", fold_change=1.0),
            ],
            cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
            disease_context=DiseaseContext.HEALTHY,
        )
    ]
    papers.append(paper4)

    return papers


# ─── Tests for Expression Extraction ──────────────────────────────────────────

class TestExpressionExtraction:
    """Test channel expression profile extraction functions."""

    def test_expression_data_point_creation(self):
        """Test creating ExpressionDataPoint objects."""
        point = ExpressionDataPoint(
            channel="PIEZO1",
            condition="osteoarthritis",
            cell_type="fibroblast_like_synoviocyte",
            species="human",
            expression_level="upregulated",
            fold_change=4.2,
            p_value=0.001,
            timepoint_hours=24.0,
            sample_size="n=6",
            statistical_test="t-test",
            notes="Significant upregulation",
        )

        assert point.channel == "PIEZO1"
        assert point.condition == "osteoarthritis"
        assert point.fold_change == 4.2
        assert point.p_value == 0.001

    def test_parse_expression_response_valid(self):
        """Test parsing valid expression JSON response."""
        response = '''
        {
          "data_points": [
            {
              "channel": "PIEZO1",
              "condition": "osteoarthritis",
              "cell_type": "fibroblast_like_synoviocyte",
              "species": "human",
              "expression_level": "upregulated",
              "fold_change": 4.2,
              "p_value": 0.001,
              "timepoint_hours": 24,
              "sample_size": "n=6",
              "statistical_test": "t-test",
              "notes": "Significant"
            },
            {
              "channel": "PIEZO1",
              "condition": "healthy",
              "cell_type": "fibroblast_like_synoviocyte",
              "species": "human",
              "expression_level": "normal",
              "fold_change": 1.0,
              "p_value": null
            }
          ]
        }
        '''

        points = parse_expression_response(response, ChannelType.PIEZO1)

        assert len(points) == 2
        assert points[0].channel == "PIEZO1"
        assert points[0].condition == "osteoarthritis"
        assert points[0].fold_change == 4.2
        assert points[1].condition == "healthy"
        assert points[1].fold_change == 1.0

    def test_parse_expression_response_empty(self):
        """Test parsing empty response."""
        response = '{"data_points": []}'
        points = parse_expression_response(response, ChannelType.PIEZO1)
        assert points == []

    def test_parse_expression_response_invalid_json(self):
        """Test parsing invalid JSON."""
        response = 'not valid json'
        points = parse_expression_response(response, ChannelType.PIEZO1)
        assert points == []

    def test_parse_expression_condition_normalization(self):
        """Test condition normalization (OA, RA, healthy)."""
        response = '''
        {
          "data_points": [
            {
              "channel": "PIEZO1",
              "condition": "OA",
              "cell_type": "synoviocyte",
              "species": "human"
            },
            {
              "channel": "PIEZO1",
              "condition": "Rheumatoid Arthritis",
              "cell_type": "synoviocyte",
              "species": "human"
            },
            {
              "channel": "PIEZO1",
              "condition": "Control",
              "cell_type": "synoviocyte",
              "species": "human"
            }
          ]
        }
        '''

        points = parse_expression_response(response, ChannelType.PIEZO1)

        # OA -> osteoarthritis
        assert points[0].condition == "osteoarthritis"
        # Rheumatoid Arthritis -> rheumatoid_arthritis
        assert points[1].condition == "rheumatoid_arthritis"
        # Control -> healthy
        assert points[2].condition == "healthy"

    def test_channel_expression_profile(self):
        """Test ChannelExpressionProfile data structure."""
        points = [
            ExpressionDataPoint(
                channel="PIEZO1",
                condition="osteoarthritis",
                cell_type="synoviocyte",
                species="human",
                fold_change=4.2,
            ),
            ExpressionDataPoint(
                channel="PIEZO1",
                condition="healthy",
                cell_type="synoviocyte",
                species="human",
                fold_change=1.0,
            ),
        ]

        profile = ChannelExpressionProfile(
            channel="PIEZO1",
            data_points=points,
            total_measurements=2,
            conditions_covered=["osteoarthritis", "healthy"],
            cell_types_covered=["synoviocyte"],
        )

        assert profile.channel == "PIEZO1"
        assert profile.total_measurements == 2
        assert "osteoarthritis" in profile.conditions_covered
        assert "healthy" in profile.conditions_covered
        assert "synoviocyte" in profile.cell_types_covered


# ─── Tests for Section 1 Structure ──────────────────────────────────────────

class TestSection1Structure:
    """Test Section 1 draft structural breakdown."""

    def test_build_section1_structure(self, sample_papers):
        """Test building the complete Section 1 structure."""
        draft = build_section1_structure(sample_papers)

        assert isinstance(draft, DraftStructure)
        assert draft.section_title
        assert draft.overall_purpose
        assert draft.outline
        assert draft.paper_inventory
        assert draft.citation_map
        assert hasattr(draft, 'topic_gaps')
        assert hasattr(draft, 'integrity_verified')
        assert hasattr(draft, 'created_at')

    def test_section1_outline_structure(self, sample_papers):
        """Test the outline has proper structure."""
        draft = build_section1_structure(sample_papers)

        outline = draft.outline
        assert outline.title
        assert outline.purpose
        assert outline.key_points
        assert outline.required_citations
        assert outline.word_target > 0
        assert len(outline.subsections) >= 1

        for sub in outline.subsections:
            assert sub.title
            assert sub.purpose
            assert sub.word_target > 0

    def test_paper_inventory_scored(self, sample_papers):
        """Test paper inventory has relevance scores."""
        draft = build_section1_structure(sample_papers)

        inventory = draft.paper_inventory
        assert len(inventory) == len(sample_papers)
        # Scores should be non-negative
        for score in inventory.values():
            assert score >= 0

    def test_citation_map(self, sample_papers):
        """Test citation map links papers to topics."""
        draft = build_section1_structure(sample_papers)

        citation_map = draft.citation_map
        assert len(citation_map) > 0
        for paper_id, points in citation_map.items():
            assert isinstance(points, list)
            assert len(points) > 0

    def test_topic_gaps_identified(self, sample_papers):
        """Test topic gaps are identified."""
        draft = build_section1_structure(sample_papers)

        gaps = draft.topic_gaps
        # May or may not have gaps depending on coverage
        assert isinstance(gaps, list)

    def test_section1_markdown_generation(self, sample_papers):
        """Test Markdown output generation."""
        markdown = build_section1_markdown(sample_papers)

        assert isinstance(markdown, str)
        assert len(markdown) > 0
        assert "# Introduction" in markdown
        assert "Paper Inventory" in markdown
        assert "Structural Outline" in markdown
        assert "Subsections" in markdown
        assert "Citation Map" in markdown

    def test_topic_coverage_analysis(self, sample_papers):
        """Test individual topic coverage analysis."""
        builder = Section1DraftBuilder(sample_papers)
        coverages = builder.analyze_coverage()

        # Should have one coverage per SECTION1_TOPIC (7 topics)
        assert len(coverages) == 7

        for coverage in coverages:
            assert isinstance(coverage, TopicCoverage)
            assert coverage.topic
            assert coverage.strength in ["strong", "moderate", "weak", "gap"]
            assert isinstance(coverage.relevant_papers, list)
            assert isinstance(coverage.relevant_chains, list)
            assert isinstance(coverage.key_findings, list)
            assert isinstance(coverage.supporting_evidence, list)

    def test_paper_inventory_scoring(self, sample_papers):
        """Test paper inventory is properly scored."""
        builder = Section1DraftBuilder(sample_papers)
        inventory = builder.build_paper_inventory()

        assert len(inventory) == len(sample_papers)
        # Papers with more chains and target channels should score higher
        for score in inventory.values():
            assert score >= 0

    def test_section_outline_total_word_target(self, sample_papers):
        """Test total word target calculation includes subsections."""
        draft = build_section1_structure(sample_papers)

        total = draft.outline.total_word_target()
        # Main outline (500) + subsections (each ~80)
        assert total >= 500

    def test_draft_structure_dataclass(self):
        """Test DraftStructure dataclass fields."""
        outline = SectionOutline(
            title="Test",
            purpose="Test purpose",
            key_points=["point 1"],
            required_citations=["paper1"],
            word_target=100,
        )

        draft = DraftStructure(
            section_title="Test Section",
            overall_purpose="Overall purpose",
            outline=outline,
            paper_inventory={"paper1": 10},
            topic_gaps=["gap1"],
            citation_map={"paper1": ["topic1"]},
            integrity_verified=True,
        )

        assert draft.section_title == "Test Section"
        assert draft.integrity_verified is True


# ─── Tests for Differential Expression Routes (conceptual) ──────────────────

class TestDifferentialExpressionConcepts:
    """Test concepts for differential expression analysis."""

    def test_healthy_vs_inflamed_conditions(self):
        """Test condition categorization."""
        healthy = ["healthy", "normal", "control"]
        inflamed = ["osteoarthritis", "rheumatoid_arthritis", "inflamed"]

        assert "healthy" in healthy
        assert "control" in healthy
        assert "osteoarthritis" in inflamed
        assert "rheumatoid_arthritis" in inflamed

    def test_target_channels(self):
        """Test Phase 2 target channels are correct."""
        channels = EXPRESSION_PROFILE_CHANNELS
        assert ChannelType.PIEZO1 in channels
        assert ChannelType.PIEZO2 in channels
        assert ChannelType.TRPV4 in channels
        assert len(channels) == 3


# ─── Tests for Phase 3: Pathway Tracer ────────────────────────────────────────

class TestPathwayTracer:
    """Test mechanotransduction pathway tracing."""

    def test_pathway_components_loaded(self):
        """Test that default components and edges are loaded."""
        pathway = MechanotransductionPathway()

        assert len(pathway.components) > 0
        assert len(pathway.edges) > 0
        assert "PIEZO1" in pathway.components
        assert "TRPV4" in pathway.components
        assert "NF-κB" in pathway.components
        assert "IL-6" in pathway.components

    def test_trace_canonical_pressure_pathway(self):
        """Test tracing the canonical pressure → PIEZO1 → Ca2+ → NF-κB → IL-6 pathway."""
        pathway = MechanotransductionPathway()
        tracer = PressurePathwayTracer(pathway)

        result = tracer.trace_pressure_to_cytokine(
            cytokine="IL-6",
            channel="PIEZO1",
            tf="NF-κB",
            signal="Ca2+_influx",
        )

        assert isinstance(result, TraceResult)
        assert result.stimulus == "barometric_pressure_drop"
        assert result.channel == "PIEZO1"
        assert "Ca2+_influx" in result.signals
        assert "NF-κB" in result.transcription_factors
        assert "IL-6" in result.cytokine_output
        assert result.probability > 0
        assert result.confidence in ["high", "medium", "low"]
        assert result.amplification >= 1.0

    def test_trace_all_pressure_pathways(self):
        """Test tracing all target cytokines from pressure."""
        pathway = MechanotransductionPathway()
        tracer = PressurePathwayTracer(pathway)

        results = tracer.trace_all_pressure_pathways()

        assert isinstance(results, dict)
        assert "IL-6" in results
        assert "TNF-α" in results
        assert "IL-1β" in results

        for cytokine, traces in results.items():
            assert isinstance(traces, list)
            assert len(traces) > 0

    def test_rank_pathways(self):
        """Test ranking pathway traces by score."""
        pathway = MechanotransductionPathway()
        tracer = PressurePathwayTracer(pathway)

        traces = tracer.trace_all_pressure_pathways()
        all_traces = [t for ts in traces.values() for t in ts]
        ranked = tracer.rank_pathways(all_traces, top_n=5)

        assert len(ranked) <= 5
        # Should be sorted by score (probability * log(amplification))
        for i in range(len(ranked) - 1):
            score_i = ranked[i].probability * math.log(ranked[i].amplification + 1)
            score_j = ranked[i+1].probability * math.log(ranked[i+1].amplification + 1)
            assert score_i >= score_j - 1e-9

    def test_compute_pathway_probability(self):
        """Test computing pathway probability for a specific chain."""
        pathway = MechanotransductionPathway()

        prob, edges = pathway.compute_pathway_probability(
            stimulus="barometric_pressure_drop",
            channel="PIEZO1",
            signal="Ca2+_influx",
            tf="NF-κB",
            cytokine="IL-6",
        )

        assert isinstance(prob, float)
        assert prob > 0
        assert len(edges) == 4  # 4 edges in the path

    def test_get_amplification_factor(self):
        """Test amplification factor calculation."""
        pathway = MechanotransductionPathway()

        amp = pathway.get_amplification_factor("barometric_pressure_drop", "IL-6")
        assert isinstance(amp, float)
        assert amp >= 1.0

    def test_case_insensitive_lookup(self):
        """Test that component lookup works case-insensitively."""
        pathway = MechanotransductionPathway()

        # These should all map to the same component
        comp1 = pathway.components.get("nf-κb")
        comp2 = pathway.components.get("NF-κB")
        comp3 = pathway.components.get("NF-kB")
        comp4 = pathway.components.get("nfkb")

        assert comp1 is not None
        assert comp1 == comp2 == comp3 == comp4

    def test_edge_lookup_case_insensitive(self):
        """Test that edge lookup works with different cases."""
        pathway = MechanotransductionPathway()

        edge = pathway.edges.get(("ca2+_influx", "nf-κb"))
        assert edge is not None
        assert edge.transition_probability > 0

    def test_update_from_chains(self):
        """Test updating pathway probabilities from extracted chains."""
        pathway = MechanotransductionPathway()

        # Create sample chains
        chain1 = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB)],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA")],
        )

        chain2 = CausalChain(
            stimulus=Stimulus(type=StimulusType.FLUID_SHEAR_STRESS, magnitude=10, unit="dyn/cm²"),
            transducers=[Transducer(channel=ChannelType.TRPV4)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB)],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein")],
        )

        pathway.update_from_chains([chain1, chain2])

        # Edge evidence counts should have increased
        edge1 = pathway.edges.get(("barometric_pressure_drop", "PIEZO1"))
        assert edge1 is not None
        assert edge1.evidence_count > 0

    def test_get_pathway_from_chain(self):
        """Test converting a CausalChain to PathwayTrace."""
        pathway = MechanotransductionPathway()

        chain = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB)],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA")],
        )

        trace = pathway.get_pathway_from_chain(chain)

        assert isinstance(trace, PathwayTrace)
        assert trace.total_probability > 0
        assert trace.amplification_factor > 0
        assert "IL-6" in trace.cytokine_output

    def test_pressure_pathway_targets(self):
        """Test the PRESSURE_PATHWAY_TARGETS configuration."""
        assert "barometric_pressure_drop" in PRESSURE_PATHWAY_TARGETS
        assert "PIEZO1" in PRESSURE_PATHWAY_TARGETS["barometric_pressure_drop"]["channels"]
        assert "NF-κB" in PRESSURE_PATHWAY_TARGETS["barometric_pressure_drop"]["tfs"]
        assert "IL-6" in PRESSURE_PATHWAY_TARGETS["barometric_pressure_drop"]["cytokines"]

    def test_pressure_cytokine_targets(self):
        """Test the PRESSURE_CYTOKINE_TARGETS list."""
        assert "IL-6" in PRESSURE_CYTOKINE_TARGETS
        assert "IL-1β" in PRESSURE_CYTOKINE_TARGETS
        assert "TNF-α" in PRESSURE_CYTOKINE_TARGETS
        assert "COX-2" in PRESSURE_CYTOKINE_TARGETS
        assert "PTGS2" in PRESSURE_CYTOKINE_TARGETS

    def test_component_identifiers(self):
        """Test component identifier aliases."""
        pathway = MechanotransductionPathway()

        # NF-κB should have multiple identifiers
        nfkb = pathway.components.get("NF-κB")
        assert nfkb is not None
        assert "NF-kB" in nfkb.identifiers
        assert "NFKB" in nfkb.identifiers

        # IL-1β should have ASCII alias
        il1b = pathway.components.get("IL-1β")
        assert il1b is not None
        assert "IL1B" in il1b.identifiers
        assert "IL1beta" in il1b.identifiers


import math

# ─── Tests for Phase 3: HIF Isolation ─────────────────────────────────────────

class TestHIFIsolation:
    """Test HIF isolation calculation utilities."""

    def test_isolation_calculator_creation(self):
        """Test creating the isolation calculator."""
        calc = HIFIsolationCalculator()
        assert calc is not None
        assert len(calc.mechanical_components) > 0
        assert len(calc.hif_components) > 0
        assert len(calc.cytokine_classification) > 0

    def test_isolate_from_chain(self):
        """Test isolation from a single causal chain."""
        chain = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[
                TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5),
                TranscriptionFactorActivation(factor=TranscriptionFactor.HIF1A, fold_change=2.0),
            ],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.2)],
        )

        results = isolate_from_chain(chain)
        assert len(results) == 1
        result = results[0]

        assert result.cytokine == "IL-6"
        assert result.total_fold_change == 4.2
        assert result.mechanical_component > 0
        assert result.hif_component >= 0
        assert result.mechanical_proportion + result.hif_proportion == pytest.approx(1.0, rel=1e-3)
        assert result.confidence in ["high", "medium", "low"]

    def test_isolate_without_hif_tf(self):
        """Test isolation when HIF-1α is not present in the chain."""
        chain = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[
                TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5),
            ],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein", fold_change=5.0)],
        )

        results = isolate_from_chain(chain)
        assert len(results) == 1
        result = results[0]

        # Without HIF TF, HIF proportion should be low
        assert result.hif_proportion <= 0.30
        assert result.mechanical_proportion >= 0.70

    def test_isolate_with_high_hif(self):
        """Test isolation when HIF-1α fold change is high."""
        chain = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[
                TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=2.0),
                TranscriptionFactorActivation(factor=TranscriptionFactor.HIF1A, fold_change=5.0),
            ],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=3.0)],
        )

        results = isolate_from_chain(chain)
        result = results[0]

        # With high HIF-1α, HIF proportion should increase
        assert result.hif_proportion > 0.30
        assert result.mechanical_proportion < 0.70

    def test_isolate_multiple_chains(self):
        """Test isolation from multiple chains."""
        chains = [
            CausalChain(
                stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
                transducers=[Transducer(channel=ChannelType.PIEZO1)],
                intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
                transcription_factors=[
                    TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5),
                    TranscriptionFactorActivation(factor=TranscriptionFactor.HIF1A, fold_change=2.0),
                ],
                cytokine_outputs=[
                    CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.2),
                    CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein", fold_change=2.5),
                ],
            ),
            CausalChain(
                stimulus=Stimulus(type=StimulusType.FLUID_SHEAR_STRESS, magnitude=15, unit="dyn/cm²"),
                transducers=[Transducer(channel=ChannelType.TRPV4)],
                intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
                transcription_factors=[
                    TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=2.8),
                ],
                cytokine_outputs=[
                    CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=3.1),
                ],
            ),
        ]

        results = isolate_from_chains(chains)
        assert len(results) == 3  # 2 cytokines from chain 1 + 1 from chain 2

    def test_pressure_pain_index(self):
        """Test pressure pain index computation."""
        chain = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[
                TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5),
            ],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.2)],
        )

        index = compute_pressure_pain_index([chain])
        assert isinstance(index, float)
        assert index >= 0

    def test_regulation_components(self):
        """Test RegulationComponent dataclass."""
        comp = RegulationComponent(
            name="PIEZO1",
            type=RegulationType.MECHANICAL,
            weight=0.95,
            hif_independence=0.98,
        )

        assert comp.name == "PIEZO1"
        assert comp.type == RegulationType.MECHANICAL
        assert comp.weight == 0.95
        assert comp.hif_independence == 0.98

    def test_isolation_result_fields(self):
        """Test IsolationResult dataclass fields."""
        result = IsolationResult(
            cytokine="IL-6",
            total_fold_change=4.0,
            mechanical_component=2.8,
            hif_component=1.2,
            mechanical_proportion=0.7,
            hif_proportion=0.3,
            confidence="high",
            details={"test": "data"},
        )

        assert result.cytokine == "IL-6"
        assert result.total_fold_change == 4.0
        assert result.mechanical_component == 2.8
        assert result.hif_component == 1.2
        assert result.mechanical_proportion == 0.7
        assert result.hif_proportion == 0.3
        assert result.confidence == "high"

    def test_cytokine_classification(self):
        """Test that cytokine classification is available."""
        calc = HIFIsolationCalculator()

        assert "IL-6" in calc.cytokine_classification
        assert "TNF-α" in calc.cytokine_classification
        assert "COX-2" in calc.cytokine_classification

        il6_class = calc.cytokine_classification["IL-6"]
        assert "mechanical" in il6_class
        assert "hif" in il6_class
        assert il6_class["mechanical"] > il6_class["hif"]

    def test_isolation_result_sum_to_one(self):
        """Test that mechanical + HIF proportions sum to 1."""
        chain = CausalChain(
            stimulus=Stimulus(type=StimulusType.BAROMETRIC_PRESSURE_DROP, magnitude=30, unit="mmHg"),
            transducers=[Transducer(channel=ChannelType.PIEZO1)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[
                TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5),
                TranscriptionFactorActivation(factor=TranscriptionFactor.HIF1A, fold_change=2.0),
            ],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.2)],
        )

        results = isolate_from_chain(chain)
        for r in results:
            total = r.mechanical_proportion + r.hif_proportion
            assert total == pytest.approx(1.0, rel=1e-3)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])