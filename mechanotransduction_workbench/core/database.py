"""Database models and data access layer for the Mechanotransduction Workbench."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

from mechanotransduction_workbench.core.config import settings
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

if TYPE_CHECKING:
    from sqlalchemy.orm import DeclarativeBase
else:
    DeclarativeBase = object

Base = declarative_base()


class PaperORM(Base):
    """ORM model for papers."""
    __tablename__ = "papers"

    id = Column(String(36), primary_key=True)
    pmid = Column(String(50), unique=True, nullable=True, index=True)
    doi = Column(String(100), unique=True, nullable=True, index=True)
    title = Column(Text, nullable=False)
    authors = Column(SQLiteJSON, default=list)
    journal = Column(String(200), nullable=True)
    publication_year = Column(Integer, nullable=True)
    publication_date = Column(DateTime, nullable=True)
    abstract = Column(Text, nullable=True)
    url = Column(Text, nullable=True)
    keywords = Column(SQLiteJSON, default=list)
    study_type = Column(String(50), nullable=True)
    cell_types = Column(SQLiteJSON, default=list)
    disease_contexts = Column(SQLiteJSON, default=list)
    species = Column(SQLiteJSON, default=list)
    full_text = Column(Text, nullable=True)
    pdf_path = Column(String(500), nullable=True)
    embedding = Column(SQLiteJSON, nullable=True)
    extraction_confidence = Column(Float, default=1.0)
    extracted_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    causal_chains = relationship("CausalChainORM", back_populates="paper", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_papers_year", "publication_year"),
        Index("idx_papers_study_type", "study_type"),
    )


class CausalChainORM(Base):
    """ORM model for causal chains."""
    __tablename__ = "causal_chains"

    id = Column(String(36), primary_key=True)
    paper_id = Column(String(36), ForeignKey("papers.id"), nullable=False, index=True)

    # Stimulus
    stimulus_type = Column(SQLEnum(StimulusType), nullable=False)
    stimulus_magnitude = Column(Float, nullable=False)
    stimulus_unit = Column(String(50), nullable=False)
    stimulus_duration = Column(Float, nullable=True)
    stimulus_frequency = Column(Float, nullable=True)
    stimulus_waveform = Column(String(50), nullable=True)
    stimulus_description = Column(Text, nullable=True)

    # Context
    cell_type = Column(SQLEnum(CellType), nullable=True)
    disease_context = Column(SQLEnum(DiseaseContext), nullable=True)
    species = Column(String(50), default="human")
    in_vivo = Column(Boolean, default=False)

    # Validation
    is_validated = Column(Boolean, default=False)
    validation_notes = Column(Text, nullable=True)

    # Relationships
    paper = relationship("PaperORM", back_populates="causal_chains")
    transducers = relationship("TransducerORM", back_populates="chain", cascade="all, delete-orphan")
    signals = relationship("SignalORM", back_populates="chain", cascade="all, delete-orphan")
    transcription_factors = relationship("TranscriptionFactorORM", back_populates="chain", cascade="all, delete-orphan")
    cytokine_outputs = relationship("CytokineOutputORM", back_populates="chain", cascade="all, delete-orphan")


class TransducerORM(Base):
    """ORM model for transducers."""
    __tablename__ = "transducers"

    id = Column(String(36), primary_key=True)
    chain_id = Column(String(36), ForeignKey("causal_chains.id"), nullable=False, index=True)
    channel = Column(SQLEnum(ChannelType), nullable=False)
    expression_level = Column(String(50), nullable=True)
    pharmacological_modulation = Column(String(100), nullable=True)
    genetic_modulation = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)

    chain = relationship("CausalChainORM", back_populates="transducers")


class SignalORM(Base):
    """ORM model for intracellular signals."""
    __tablename__ = "signals"

    id = Column(String(36), primary_key=True)
    chain_id = Column(String(36), ForeignKey("causal_chains.id"), nullable=False, index=True)
    signal_type = Column(String(50), nullable=False)
    magnitude = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    time_to_peak = Column(Float, nullable=True)
    duration = Column(Float, nullable=True)
    inhibitor_used = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)

    chain = relationship("CausalChainORM", back_populates="signals")


class TranscriptionFactorORM(Base):
    """ORM model for transcription factor activations."""
    __tablename__ = "transcription_factors"

    id = Column(String(36), primary_key=True)
    chain_id = Column(String(36), ForeignKey("causal_chains.id"), nullable=False, index=True)
    factor = Column(SQLEnum(TranscriptionFactor), nullable=False)
    activation_method = Column(String(100), nullable=True)
    fold_change = Column(Float, nullable=True)
    p_value = Column(Float, nullable=True)
    timepoint_hours = Column(Float, nullable=True)
    inhibitor_used = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)

    chain = relationship("CausalChainORM", back_populates="transcription_factors")


class CytokineOutputORM(Base):
    """ORM model for cytokine outputs."""
    __tablename__ = "cytokine_outputs"

    id = Column(String(36), primary_key=True)
    chain_id = Column(String(36), ForeignKey("causal_chains.id"), nullable=False, index=True)
    cytokine = Column(SQLEnum(Cytokine), nullable=False)
    measurement_type = Column(String(50), nullable=False)
    fold_change = Column(Float, nullable=True)
    absolute_value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=True)
    p_value = Column(Float, nullable=True)
    timepoint_hours = Column(Float, nullable=True)
    statistical_test = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)

    chain = relationship("CausalChainORM", back_populates="cytokine_outputs")


# Database engine and session
engine = create_engine(
    settings.database_url.replace("sqlite+aiosqlite", "sqlite"),
    echo=settings.debug,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize database tables."""
    # The default SQLite URL is relative to the working directory
    # (./data/...), and SQLite will not create missing parent folders —
    # a packaged executable or a fresh checkout may start in a directory
    # without one, so create it first.
    db_file = engine.url.database
    if db_file and db_file != ":memory:":
        Path(db_file).parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)


def get_db() -> Session:
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Conversion functions
def paper_to_orm(paper: PaperMetadata) -> PaperORM:
    """Convert PaperMetadata to ORM."""
    return PaperORM(
        id=str(paper.id),
        pmid=paper.pmid,
        doi=paper.doi,
        title=paper.title,
        authors=paper.authors,
        journal=paper.journal,
        publication_year=paper.publication_year,
        publication_date=paper.publication_date,
        abstract=paper.abstract,
        url=paper.url,
        keywords=paper.keywords,
        study_type=paper.study_type,
        cell_types=[ct.value for ct in paper.cell_types],
        disease_contexts=[dc.value for dc in paper.disease_contexts],
        species=paper.species,
        full_text=paper.full_text,
        pdf_path=paper.pdf_path,
        embedding=paper.embedding,
        extraction_confidence=paper.extraction_confidence,
        extracted_at=paper.extracted_at,
    )


def orm_to_paper(orm: PaperORM) -> PaperMetadata:
    """Convert ORM to PaperMetadata."""
    return PaperMetadata(
        id=UUID(orm.id),
        pmid=orm.pmid,
        doi=orm.doi,
        title=orm.title,
        authors=orm.authors or [],
        journal=orm.journal,
        publication_year=orm.publication_year,
        publication_date=orm.publication_date,
        abstract=orm.abstract,
        url=orm.url,
        keywords=orm.keywords or [],
        study_type=orm.study_type,
        cell_types=[CellType(ct) for ct in (orm.cell_types or [])],
        disease_contexts=[DiseaseContext(dc) for dc in (orm.disease_contexts or [])],
        species=orm.species or ["human"],
        full_text=orm.full_text,
        pdf_path=orm.pdf_path,
        embedding=orm.embedding,
        extraction_confidence=orm.extraction_confidence,
        extracted_at=orm.extracted_at,
    )


def chain_to_orm(chain: CausalChain, paper_id: str) -> CausalChainORM:
    """Convert CausalChain to ORM."""
    chain_orm = CausalChainORM(
        id=str(chain.id),
        paper_id=paper_id,
        stimulus_type=chain.stimulus.type,
        stimulus_magnitude=chain.stimulus.magnitude,
        stimulus_unit=chain.stimulus.unit,
        stimulus_duration=chain.stimulus.duration_seconds,
        stimulus_frequency=chain.stimulus.frequency_hz,
        stimulus_waveform=chain.stimulus.waveform,
        stimulus_description=chain.stimulus.description,
        cell_type=chain.cell_type,
        disease_context=chain.disease_context,
        species=chain.species,
        in_vivo=chain.in_vivo,
        is_validated=chain.is_validated,
        validation_notes=chain.validation_notes,
    )

    # Add transducers
    for t in chain.transducers:
        chain_orm.transducers.append(TransducerORM(
            id=str(t.id),
            chain_id=str(chain.id),
            channel=t.channel,
            expression_level=t.expression_level,
            pharmacological_modulation=t.pharmacological_modulation,
            genetic_modulation=t.genetic_modulation,
            notes=t.notes,
        ))

    # Add signals
    for s in chain.intracellular_signals:
        chain_orm.signals.append(SignalORM(
            id=str(s.id),
            chain_id=str(chain.id),
            signal_type=s.signal_type,
            magnitude=s.magnitude,
            unit=s.unit,
            time_to_peak=s.time_to_peak_seconds,
            duration=s.duration_seconds,
            inhibitor_used=s.inhibitor_used,
            notes=s.notes,
        ))

    # Add transcription factors
    for tf in chain.transcription_factors:
        chain_orm.transcription_factors.append(TranscriptionFactorORM(
            id=str(tf.id),
            chain_id=str(chain.id),
            factor=tf.factor,
            activation_method=tf.activation_method,
            fold_change=tf.fold_change,
            p_value=tf.p_value,
            timepoint_hours=tf.timepoint_hours,
            inhibitor_used=tf.inhibitor_used,
            notes=tf.notes,
        ))

    # Add cytokine outputs
    for c in chain.cytokine_outputs:
        chain_orm.cytokine_outputs.append(CytokineOutputORM(
            id=str(c.id),
            chain_id=str(chain.id),
            cytokine=c.cytokine,
            measurement_type=c.measurement_type,
            fold_change=c.fold_change,
            absolute_value=c.absolute_value,
            unit=c.unit,
            p_value=c.p_value,
            timepoint_hours=c.timepoint_hours,
            statistical_test=c.statistical_test,
            notes=c.notes,
        ))

    return chain_orm


def orm_to_chain(orm: CausalChainORM) -> CausalChain:
    """Convert ORM to CausalChain."""
    stimulus = Stimulus(
        id=UUID(orm.id),  # Reuse chain ID for stimulus
        type=orm.stimulus_type,
        magnitude=orm.stimulus_magnitude,
        unit=orm.stimulus_unit,
        duration_seconds=orm.stimulus_duration,
        frequency_hz=orm.stimulus_frequency,
        waveform=orm.stimulus_waveform,
        description=orm.stimulus_description,
    )

    return CausalChain(
        id=UUID(orm.id),
        stimulus=stimulus,
        transducers=[
            Transducer(
                id=UUID(t.id),
                channel=t.channel,
                expression_level=t.expression_level,
                pharmacological_modulation=t.pharmacological_modulation,
                genetic_modulation=t.genetic_modulation,
                notes=t.notes,
            )
            for t in orm.transducers
        ],
        intracellular_signals=[
            IntracellularSignal(
                id=UUID(s.id),
                signal_type=s.signal_type,
                magnitude=s.magnitude,
                unit=s.unit,
                time_to_peak_seconds=s.time_to_peak,
                duration_seconds=s.duration,
                inhibitor_used=s.inhibitor_used,
                notes=s.notes,
            )
            for s in orm.signals
        ],
        transcription_factors=[
            TranscriptionFactorActivation(
                id=UUID(tf.id),
                factor=tf.factor,
                activation_method=tf.activation_method,
                fold_change=tf.fold_change,
                p_value=tf.p_value,
                timepoint_hours=tf.timepoint_hours,
                inhibitor_used=tf.inhibitor_used,
                notes=tf.notes,
            )
            for tf in orm.transcription_factors
        ],
        cytokine_outputs=[
            CytokineOutput(
                id=UUID(c.id),
                cytokine=c.cytokine,
                measurement_type=c.measurement_type,
                fold_change=c.fold_change,
                absolute_value=c.absolute_value,
                unit=c.unit,
                p_value=c.p_value,
                timepoint_hours=c.timepoint_hours,
                statistical_test=c.statistical_test,
                notes=c.notes,
            )
            for c in orm.cytokine_outputs
        ],
        cell_type=orm.cell_type,
        disease_context=orm.disease_context,
        species=orm.species,
        in_vivo=orm.in_vivo,
        is_validated=orm.is_validated,
        validation_notes=orm.validation_notes,
    )
