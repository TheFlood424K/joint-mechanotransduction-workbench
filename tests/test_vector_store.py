"""Tests for vector store and embeddings."""

import pytest
import numpy as np
from mechanotransduction_workbench.core.vector_store import VectorStore, get_vector_store
from mechanotransduction_workbench.core.models import PaperMetadata, CausalChain, Stimulus, Transducer, IntracellularSignal, TranscriptionFactorActivation, CytokineOutput
from mechanotransduction_workbench.core.models import StimulusType, ChannelType, CellType, TranscriptionFactor, Cytokine, DiseaseContext


@pytest.fixture
def vector_store(tmp_path):
    """Create a test vector store."""
    db_path = str(tmp_path / "test_vectors.db")
    store = VectorStore(db_path)
    yield store
    store.close()


@pytest.fixture
def sample_paper():
    return PaperMetadata(
        pmid="12345678",
        title="PIEZO1 mediates mechanotransduction in osteoarthritis",
        authors=["Smith J", "Jones K"],
        journal="Nature Medicine",
        publication_year=2024,
        abstract="We demonstrate that PIEZO1 channels are essential for fluid shear stress responses in synovial fibroblasts.",
        keywords=["PIEZO1", "osteoarthritis", "mechanotransduction", "synovium"],
    )


@pytest.fixture
def sample_chain():
    return CausalChain(
        stimulus=Stimulus(
            type=StimulusType.FLUID_SHEAR_STRESS,
            magnitude=15.0,
            unit="dyn/cm²",
        ),
        transducers=[Transducer(channel=ChannelType.PIEZO1)],
        intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
        transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB)],
        cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.0)],
        cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
        disease_context=DiseaseContext.OSTEOARTHRITIS,
    )


class TestVectorStore:
    def test_embed_text(self, vector_store):
        embedding = vector_store.embed_text("PIEZO1 is a mechanosensitive ion channel")

        assert isinstance(embedding, np.ndarray)
        assert embedding.shape == (384,)
        assert embedding.dtype == np.float32
        # Check it's normalized (unit vector) - only if model is loaded
        if vector_store.model is not None:
            norm = np.linalg.norm(embedding)
            assert abs(norm - 1.0) < 0.01

    def test_embed_paper(self, vector_store, sample_paper):
        embedding = vector_store.embed_paper(sample_paper)

        assert isinstance(embedding, np.ndarray)
        assert embedding.shape == (384,)

    def test_embed_chain(self, vector_store, sample_chain):
        embedding = vector_store.embed_chain(sample_chain)

        assert isinstance(embedding, np.ndarray)
        assert embedding.shape == (384,)

    def test_add_and_search_paper(self, vector_store, sample_paper):
        # Add paper
        vector_store.add_paper(sample_paper)

        # Search
        results = vector_store.search_papers("PIEZO1 osteoarthritis", k=5)

        assert len(results) >= 1
        paper_id, distance = results[0]
        assert paper_id == str(sample_paper.id)
        assert distance >= 0  # distance is non-negative

    def test_add_and_search_chain(self, vector_store, sample_chain):
        vector_store.add_chain(sample_chain)

        results = vector_store.search_chains("fluid shear stress PIEZO1 IL-6", k=5)

        assert len(results) >= 1
        chain_id, distance = results[0]
        assert chain_id == str(sample_chain.id)

    def test_get_embeddings(self, vector_store, sample_paper, sample_chain):
        vector_store.add_paper(sample_paper)
        vector_store.add_chain(sample_chain)

        paper_emb = vector_store.get_paper_embedding(str(sample_paper.id))
        chain_emb = vector_store.get_chain_embedding(str(sample_chain.id))

        assert paper_emb is not None
        assert chain_emb is not None
        assert paper_emb.shape == (384,)
        assert chain_emb.shape == (384,)

    def test_delete(self, vector_store, sample_paper, sample_chain):
        vector_store.add_paper(sample_paper)
        vector_store.add_chain(sample_chain)

        vector_store.delete_paper(str(sample_paper.id))
        vector_store.delete_chain(str(sample_chain.id))

        assert vector_store.get_paper_embedding(str(sample_paper.id)) is None
        assert vector_store.get_chain_embedding(str(sample_chain.id)) is None

    def test_search_empty(self, vector_store):
        results = vector_store.search_papers("nonexistent query", k=5)
        assert results == []

        results = vector_store.search_chains("nonexistent query", k=5)
        assert results == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])