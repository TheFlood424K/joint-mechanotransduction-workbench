"""Tests for core biomedical models."""


import pytest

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


class TestStimulus:
    def test_stimulus_creation(self):
        stim = Stimulus(
            type=StimulusType.FLUID_SHEAR_STRESS,
            magnitude=10.0,
            unit="dyn/cm²",
            duration_seconds=3600,
            frequency_hz=1.0,
            waveform="sinusoidal",
        )
        assert stim.type == StimulusType.FLUID_SHEAR_STRESS
        assert stim.magnitude == 10.0
        assert stim.unit == "dyn/cm²"
        assert stim.duration_seconds == 3600

    def test_stimulus_barometric_pressure(self):
        stim = Stimulus(
            type=StimulusType.BAROMETRIC_PRESSURE_DROP,
            magnitude=30,
            unit="mmHg",
        )
        assert stim.type == StimulusType.BAROMETRIC_PRESSURE_DROP
        assert stim.magnitude == 30


class TestTransducer:
    def test_transducer_piezo1(self):
        trans = Transducer(
            channel=ChannelType.PIEZO1,
            expression_level="high",
            pharmacological_modulation="Yoda1",
        )
        assert trans.channel == ChannelType.PIEZO1
        assert trans.pharmacological_modulation == "Yoda1"

    def test_transducer_trpv4_knockdown(self):
        trans = Transducer(
            channel=ChannelType.TRPV4,
            expression_level="knockdown",
            genetic_modulation="siRNA",
        )
        assert trans.channel == ChannelType.TRPV4
        assert trans.genetic_modulation == "siRNA"


class TestCausalChain:
    def test_simple_chain(self):
        chain = CausalChain(
            stimulus=Stimulus(
                type=StimulusType.FLUID_SHEAR_STRESS,
                magnitude=15,
                unit="dyn/cm²",
            ),
            transducers=[
                Transducer(channel=ChannelType.PIEZO1),
            ],
            intracellular_signals=[
                IntracellularSignal(signal_type="Ca2+_influx"),
            ],
            transcription_factors=[
                TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB),
            ],
            cytokine_outputs=[
                CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=3.5),
            ],
            cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
            disease_context=DiseaseContext.OSTEOARTHRITIS,
        )

        assert len(chain.transducers) == 1
        assert chain.transducers[0].channel == ChannelType.PIEZO1
        assert len(chain.cytokine_outputs) == 1
        assert chain.cytokine_outputs[0].cytokine == Cytokine.IL_6
        assert chain.cytokine_outputs[0].fold_change == 3.5

    def test_trace_pathway(self):
        chain = CausalChain(
            stimulus=Stimulus(
                type=StimulusType.FLUID_SHEAR_STRESS,
                magnitude=10,
                unit="dyn/cm²",
            ),
            transducers=[Transducer(channel=ChannelType.TRPV4)],
            intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
            transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB)],
            cytokine_outputs=[CytokineOutput(cytokine=Cytokine.TNF_A, measurement_type="protein")],
        )

        trace = chain.trace_pathway()
        assert len(trace) == 5
        assert "fluid_shear_stress" in trace[0].lower()
        assert "TRPV4" in trace[1]
        assert "Ca2+_influx" in trace[2]
        assert "NF-κB" in trace[3]
        assert "TNF-α" in trace[4]


class TestPaperMetadata:
    def test_paper_creation(self):
        paper = PaperMetadata(
            pmid="12345678",
            doi="10.1038/example",
            title="Mechanotransduction in osteoarthritis",
            authors=["Smith J", "Jones A"],
            journal="Nature",
            publication_year=2024,
            abstract="We studied PIEZO1 in OA...",
        )

        assert paper.pmid == "12345678"
        assert paper.doi == "10.1038/example"
        assert len(paper.authors) == 2
        assert paper.publication_year == 2024


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
