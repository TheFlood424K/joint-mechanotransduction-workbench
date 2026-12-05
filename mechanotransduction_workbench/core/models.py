"""Core biomedical data models for mechanotransduction research."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class StimulusType(str, Enum):
    """Types of mechanical stimuli."""
    BAROMETRIC_PRESSURE_DROP = "barometric_pressure_drop"
    FLUID_SHEAR_STRESS = "fluid_shear_stress"
    MECHANICAL_LOADING = "mechanical_loading"
    CYCLIC_STRAIN = "cyclic_strain"
    STATIC_COMPRESSION = "static_compression"
    SUBSTRATE_STIFFNESS = "substrate_stiffness"
    CELL_STRETCH = "cell_stretch"
    OSMOTIC_STRESS = "osmotic_stress"
    OTHER = "other"


class ChannelType(str, Enum):
    """Mechanosensitive ion channel types."""
    PIEZO1 = "PIEZO1"
    PIEZO2 = "PIEZO2"
    TRPV4 = "TRPV4"
    TRPV1 = "TRPV1"
    TRPA1 = "TRPA1"
    TRPC1 = "TRPC1"
    TRPC6 = "TRPC6"
    KCNA1 = "KCNA1"
    KCNQ = "KCNQ"
    P2X = "P2X"
    OTHER = "OTHER"


class CellType(str, Enum):
    """Cell types relevant to joint mechanotransduction."""
    FIBROBLAST_LIKE_SYNOVIOCYTE = "fibroblast_like_synoviocyte"
    CHONDROCYTE = "chondrocyte"
    OSTEOBLAST = "osteoblast"
    OSTEOCLAST = "osteoclast"
    MESENCHYMAL_STEM_CELL = "mesenchymal_stem_cell"
    MACROPHAGE = "macrophage"
    T_CELL = "t_cell"
    B_CELL = "b_cell"
    NEUTROPHIL = "neutrophil"
    ENDOTHELIAL_CELL = "endothelial_cell"
    OTHER = "other"


class TranscriptionFactor(str, Enum):
    """Key transcription factors in mechanotransduction pathways."""
    NF_KB = "NF-κB"
    AP1 = "AP-1"
    STAT3 = "STAT3"
    HIF1A = "HIF-1α"
    YAP_TAZ = "YAP/TAZ"
    MRTF_A = "MRTF-A"
    RUNX2 = "RUNX2"
    SOX9 = "SOX9"
    NFAT = "NFAT"
    CREB = "CREB"
    OTHER = "OTHER"


class Cytokine(str, Enum):
    """Key inflammatory cytokines and mediators."""
    IL_6 = "IL-6"
    IL_1B = "IL-1β"
    TNF_A = "TNF-α"
    IL_17 = "IL-17"
    IL_23 = "IL-23"
    IL_10 = "IL-10"
    TGF_B = "TGF-β"
    COX_2 = "COX-2"
    PGE2 = "PGE2"
    MMP_1 = "MMP-1"
    MMP_3 = "MMP-3"
    MMP_13 = "MMP-13"
    ADAMTS_4 = "ADAMTS-4"
    ADAMTS_5 = "ADAMTS-5"
    CCL2 = "CCL2"
    CXCL8 = "CXCL8"
    OTHER = "OTHER"


class DiseaseContext(str, Enum):
    """Rheumatic disease contexts."""
    OSTEOARTHRITIS = "osteoarthritis"
    RHEUMATOID_ARTHRITIS = "rheumatoid_arthritis"
    PSORIATIC_ARTHRITIS = "psoriatic_arthritis"
    ANKYLOSING_SPONDYLITIS = "ankylosing_spondylitis"
    GOUT = "gout"
    SYSTEMIC_LUPUS = "systemic_lupus_erythematosus"
    HEALTHY = "healthy"
    OTHER = "other"


class PressureUnit(str, Enum):
    """Units for pressure measurements."""
    MMHG = "mmHg"
    KPA = "kPa"
    PA = "Pa"
    ATM = "atm"
    BAR = "bar"
    PSI = "psi"


class ShearStressUnit(str, Enum):
    """Units for shear stress measurements."""
    DYN_CM2 = "dyn/cm²"
    PA = "Pa"
    N_M2 = "N/m²"


class StrainUnit(str, Enum):
    """Units for strain measurements."""
    PERCENT = "%"
    MICROSTRAIN = "µε"
    RATIO = "ratio"


class Stimulus(BaseModel):
    """Mechanical stimulus applied in an experiment."""
    id: UUID = Field(default_factory=uuid4)
    type: StimulusType
    magnitude: float
    unit: str  # Using str to allow flexible units
    duration_seconds: float | None = None
    frequency_hz: float | None = None
    waveform: str | None = None  # e.g., "sinusoidal", "square", "ramp"
    description: str | None = None

    @field_validator('unit', mode='before')
    @classmethod
    def validate_unit(cls, v):
        return str(v).strip()

    def __repr__(self) -> str:
        return f"<Stimulus {self.type.value} magnitude={self.magnitude} {self.unit}>"


class Transducer(BaseModel):
    """Mechanosensitive ion channel (transducer)."""
    id: UUID = Field(default_factory=uuid4)
    channel: ChannelType
    expression_level: str | None = None  # e.g., "high", "low", "induced", "knockdown", "knockout"
    pharmacological_modulation: str | None = None  # e.g., "GsMTx4", "Yoda1", "GSK205", "HC-067047"
    genetic_modulation: str | None = None  # e.g., "siRNA", "CRISPR", "overexpression"
    notes: str | None = None


class IntracellularSignal(BaseModel):
    """Intracellular signaling event."""
    id: UUID = Field(default_factory=uuid4)
    signal_type: Literal["Ca2+_influx", "Ca2+_release", "ROS", "MAPK", "PI3K_AKT", "RHO_GTPASE", "OTHER"]
    magnitude: float | None = None
    unit: str | None = None
    time_to_peak_seconds: float | None = None
    duration_seconds: float | None = None
    inhibitor_used: str | None = None
    notes: str | None = None


class TranscriptionFactorActivation(BaseModel):
    """Transcription factor activation event."""
    id: UUID = Field(default_factory=uuid4)
    factor: TranscriptionFactor
    activation_method: str | None = None  # e.g., "nuclear_translocation", "phosphorylation", "DNA_binding"
    fold_change: float | None = None
    p_value: float | None = None
    timepoint_hours: float | None = None
    inhibitor_used: str | None = None
    notes: str | None = None


class CytokineOutput(BaseModel):
    """Cytokine/gene expression output."""
    id: UUID = Field(default_factory=uuid4)
    cytokine: Cytokine
    measurement_type: Literal["mRNA", "protein", "secreted_protein", "activity"]
    fold_change: float | None = None
    absolute_value: float | None = None
    unit: str | None = None
    p_value: float | None = None
    timepoint_hours: float | None = None
    statistical_test: str | None = None
    notes: str | None = None


class CausalChain(BaseModel):
    """Complete causal chain from stimulus to cytokine output."""
    id: UUID = Field(default_factory=uuid4)
    stimulus: Stimulus
    transducers: list[Transducer] = Field(default_factory=list)
    intracellular_signals: list[IntracellularSignal] = Field(default_factory=list)
    transcription_factors: list[TranscriptionFactorActivation] = Field(default_factory=list)
    cytokine_outputs: list[CytokineOutput] = Field(default_factory=list)

    # Metadata
    cell_type: CellType | None = None
    disease_context: DiseaseContext | None = None
    species: str = "human"
    in_vivo: bool = False

    # Validation
    is_validated: bool = False
    validation_notes: str | None = None

    def trace_pathway(self) -> list[str]:
        """Generate a human-readable pathway trace."""
        steps = []
        steps.append(f"Stimulus: {self.stimulus.type.value} ({self.stimulus.magnitude} {self.stimulus.unit})")
        for t in self.transducers:
            mod = f" [{t.pharmacological_modulation or t.genetic_modulation}]" if t.pharmacological_modulation or t.genetic_modulation else ""
            steps.append(f"  → Channel: {t.channel.value}{mod}")
        for s in self.intracellular_signals:
            steps.append(f"  → Signal: {s.signal_type}")
        for tf in self.transcription_factors:
            steps.append(f"  → TF: {tf.factor.value} ({tf.activation_method or 'activated'})")
        for c in self.cytokine_outputs:
            steps.append(f"  → Output: {c.cytokine.value} ({c.measurement_type}, {c.fold_change or '?'}x)")
        return steps


class PaperMetadata(BaseModel):
    """Bibliographic metadata for a research paper."""
    id: UUID = Field(default_factory=uuid4)
    pmid: str | None = None
    doi: str | None = None
    title: str
    authors: list[str] = Field(default_factory=list)
    journal: str | None = None
    publication_year: int | None = None
    publication_date: datetime | None = None
    abstract: str | None = None
    url: str | None = None
    keywords: list[str] = Field(default_factory=list)

    # Study details
    study_type: Literal["in_vitro", "in_vivo", "ex_vivo", "clinical", "review", "meta_analysis"] | None = None
    cell_types: list[CellType] = Field(default_factory=list)
    disease_contexts: list[DiseaseContext] = Field(default_factory=list)
    species: list[str] = Field(default_factory=lambda: ["human"])

    # Extracted data
    causal_chains: list[CausalChain] = Field(default_factory=list)
    extracted_at: datetime = Field(default_factory=datetime.utcnow)
    extraction_confidence: float = 1.0  # 0-1

    # Full text
    full_text: str | None = None
    pdf_path: str | None = None

    # Embeddings for vector search
    embedding: list[float] | None = None


class ExtractionResult(BaseModel):
    """Result of automated extraction from a paper."""
    paper: PaperMetadata
    extracted_chains: list[CausalChain] = Field(default_factory=list)
    extraction_errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    processing_time_seconds: float = 0.0


# Type aliases for convenience
StimulusDict = dict[str, Any]
TransducerDict = dict[str, Any]
SignalDict = dict[str, Any]
TFDict = dict[str, Any]
CytokineDict = dict[str, Any]
