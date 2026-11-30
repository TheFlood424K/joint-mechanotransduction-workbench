"""Tests for database models and operations."""

import pytest

from mechanotransduction_workbench.core.database import (
    CausalChainORM,
    CytokineOutputORM,
    PaperORM,
    SignalORM,
    TranscriptionFactorORM,
    TransducerORM,
    chain_to_orm,
    get_db,
    init_db,
    orm_to_chain,
    orm_to_paper,
    paper_to_orm,
)
from mechanotransduction_workbench.core.models import (
    CausalChain,
    CellType,
    ChannelType,
    Cytokine,
    CytokineOutput,
    DiseaseContext,
    IntracellularSignal,
    PaperMetadata,
    Stimulus,
    StimulusType,
    TranscriptionFactor,
    TranscriptionFactorActivation,
    Transducer,
)


@pytest.fixture(scope="module")
def db_session():
    """Create a test database session."""
    init_db()
    db = next(get_db())
    yield db
    db.close()


@pytest.fixture
def sample_paper():
    """Create a sample paper."""
    import uuid
    return PaperMetadata(
        pmid=f"12345678-{uuid.uuid4().hex[:8]}",
        doi=f"10.1038/test.{uuid.uuid4().hex[:8]}",
        title="Test Paper: PIEZO1 in Osteoarthritis",
        authors=["Author A", "Author B"],
        journal="Test Journal",
        publication_year=2024,
        abstract="This is a test abstract about PIEZO1.",
        keywords=["PIEZO1", "osteoarthritis", "mechanotransduction"],
        cell_types=[CellType.FIBROBLAST_LIKE_SYNOVIOCYTE],
        disease_contexts=[DiseaseContext.OSTEOARTHRITIS],
    )


@pytest.fixture
def sample_chain():
    """Create a sample causal chain."""
    return CausalChain(
        stimulus=Stimulus(
            type=StimulusType.FLUID_SHEAR_STRESS,
            magnitude=10.0,
            unit="dyn/cm²",
            duration_seconds=3600,
        ),
        transducers=[
            Transducer(channel=ChannelType.PIEZO1, expression_level="high"),
            Transducer(channel=ChannelType.TRPV4, pharmacological_modulation="GSK205"),
        ],
        intracellular_signals=[
            IntracellularSignal(signal_type="Ca2+_influx", magnitude=2.5, unit="fold"),
        ],
        transcription_factors=[
            TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.0, p_value=0.01),
        ],
        cytokine_outputs=[
            CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.5, p_value=0.001),
            CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein", fold_change=2.0),
        ],
        cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
        disease_context=DiseaseContext.OSTEOARTHRITIS,
        species="human",
        in_vivo=False,
    )


class TestPaperORM:
    def test_paper_to_orm(self, sample_paper):
        orm = paper_to_orm(sample_paper)

        assert isinstance(orm, PaperORM)
        assert orm.pmid == sample_paper.pmid
        assert orm.doi == sample_paper.doi
        assert orm.title == sample_paper.title
        assert len(orm.authors) == 2
        assert orm.publication_year == sample_paper.publication_year
        assert "PIEZO1" in orm.keywords
        assert "fibroblast_like_synoviocyte" in orm.cell_types
        assert "osteoarthritis" in orm.disease_contexts

    def test_orm_to_paper(self, sample_paper):
        orm = paper_to_orm(sample_paper)
        paper = orm_to_paper(orm)

        assert isinstance(paper, PaperMetadata)
        assert paper.pmid == sample_paper.pmid
        assert paper.doi == sample_paper.doi
        assert paper.title == sample_paper.title
        assert paper.authors == sample_paper.authors
        assert paper.publication_year == sample_paper.publication_year
        assert paper.cell_types == sample_paper.cell_types
        assert paper.disease_contexts == sample_paper.disease_contexts


class TestChainORM:
    def test_chain_to_orm(self, sample_chain):
        paper_id = "test-paper-id"
        orm = chain_to_orm(sample_chain, paper_id)

        assert isinstance(orm, CausalChainORM)
        assert orm.paper_id == paper_id
        assert orm.stimulus_type == StimulusType.FLUID_SHEAR_STRESS
        assert orm.stimulus_magnitude == 10.0
        assert orm.stimulus_unit == "dyn/cm²"
        assert orm.stimulus_duration == 3600
        assert orm.cell_type == CellType.FIBROBLAST_LIKE_SYNOVIOCYTE
        assert orm.disease_context == DiseaseContext.OSTEOARTHRITIS
        assert orm.species == "human"
        assert orm.in_vivo == False

    def test_orm_to_chain(self, sample_chain):
        paper_id = "test-paper-id"
        orm = chain_to_orm(sample_chain, paper_id)

        # Manually add related objects for full conversion test
        # In real usage, these would be loaded via relationships
        chain = orm_to_chain(orm)

        assert isinstance(chain, CausalChain)
        assert chain.stimulus.type == StimulusType.FLUID_SHEAR_STRESS
        assert chain.stimulus.magnitude == 10.0
        assert chain.cell_type == CellType.FIBROBLAST_LIKE_SYNOVIOCYTE


class TestDatabaseOperations:
    def test_create_and_read_paper(self, db_session, sample_paper):
        # Clear any existing test data
        db_session.query(PaperORM).filter(PaperORM.pmid == sample_paper.pmid).delete()
        db_session.commit()

        # Create
        orm = paper_to_orm(sample_paper)
        db_session.add(orm)
        db_session.commit()

        # Read
        retrieved = db_session.query(PaperORM).filter(PaperORM.pmid == sample_paper.pmid).first()
        assert retrieved is not None
        assert retrieved.title == sample_paper.title
        assert retrieved.pmid == sample_paper.pmid

    def test_create_chain_with_relations(self, db_session, sample_paper, sample_chain):
        # Create paper first
        paper_orm = paper_to_orm(sample_paper)
        db_session.add(paper_orm)
        db_session.commit()

        # Create chain
        chain_orm = chain_to_orm(sample_chain, str(sample_paper.id))
        db_session.add(chain_orm)
        db_session.commit()

        # Verify chain was created
        retrieved = db_session.query(CausalChainORM).filter(
            CausalChainORM.paper_id == str(sample_paper.id)
        ).first()
        assert retrieved is not None
        assert retrieved.stimulus_type == StimulusType.FLUID_SHEAR_STRESS

        # Verify transducers
        transducers = db_session.query(TransducerORM).filter(
            TransducerORM.chain_id == retrieved.id
        ).all()
        assert len(transducers) == 2
        assert transducers[0].channel == ChannelType.PIEZO1
        assert transducers[1].channel == ChannelType.TRPV4

        # Verify signals
        signals = db_session.query(SignalORM).filter(
            SignalORM.chain_id == retrieved.id
        ).all()
        assert len(signals) == 1
        assert signals[0].signal_type == "Ca2+_influx"

        # Verify TFs
        tfs = db_session.query(TranscriptionFactorORM).filter(
            TranscriptionFactorORM.chain_id == retrieved.id
        ).all()
        assert len(tfs) == 1
        assert tfs[0].factor == TranscriptionFactor.NF_KB
        assert tfs[0].fold_change == 3.0

        # Verify cytokines
        cytokines = db_session.query(CytokineOutputORM).filter(
            CytokineOutputORM.chain_id == retrieved.id
        ).all()
        assert len(cytokines) == 2
        assert cytokines[0].cytokine == Cytokine.IL_6
        assert cytokines[1].cytokine == Cytokine.TNF_A


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
