"""Vector search and embeddings for paper similarity and retrieval."""

from __future__ import annotations
from typing import List, Optional, Dict, Any, Tuple
from pathlib import Path
import json
import numpy as np
import sqlite3
from loguru import logger

from mechanotransduction_workbench.core.config import settings
from mechanotransduction_workbench.core.models import PaperMetadata, CausalChain

# Optional sqlite-vec
try:
    import sqlite_vec
    HAS_SQLITE_VEC = True
except ImportError:
    HAS_SQLITE_VEC = False
    sqlite_vec = None


class VectorStore:
    """Vector database for paper and chain embeddings using sqlite-vec."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or settings.vector_db_path
        self.model = None
        self._model_loaded = False
        self._has_vec = HAS_SQLITE_VEC
        self._init_db()

    def _init_db(self):
        """Initialize sqlite-vec database."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)

        if self._has_vec:
            try:
                self.conn.enable_load_extension(True)
                sqlite_vec.load(self.conn)
                self.conn.enable_load_extension(False)
            except Exception as e:
                logger.warning(f"sqlite-vec extension not available: {e}")
                self._has_vec = False

        if self._has_vec:
            # Create virtual tables for vectors
            self.conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS paper_embeddings USING vec0(
                    paper_id TEXT PRIMARY KEY,
                    embedding FLOAT[384]
                )
            """)

            self.conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS chain_embeddings USING vec0(
                    chain_id TEXT PRIMARY KEY,
                    embedding FLOAT[384]
                )
            """)
        else:
            # Fallback: regular tables for embeddings
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS paper_embeddings (
                    paper_id TEXT PRIMARY KEY,
                    embedding TEXT  -- JSON array
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS chain_embeddings (
                    chain_id TEXT PRIMARY KEY,
                    embedding TEXT  -- JSON array
                )
            """)

        self.conn.commit()
        logger.info(f"Vector store initialized at {self.db_path}")

    def _load_model(self):
        """Load the embedding model lazily."""
        if self._model_loaded:
            return
        self._model_loaded = True
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(settings.embedding_model)
            logger.info(f"Loaded embedding model: {settings.embedding_model}")
        except Exception as e:
            logger.warning(f"Failed to load embedding model: {e}")
            self.model = None

    def embed_text(self, text: str) -> np.ndarray:
        """Generate embedding for text."""
        if self.model is None:
            # Fallback: random embedding for testing
            return np.random.randn(settings.embedding_dim).astype(np.float32)
        return self.model.encode(text, convert_to_numpy=True, normalize_embeddings=True)

    def embed_paper(self, paper: PaperMetadata) -> np.ndarray:
        """Generate embedding for a paper from title + abstract."""
        text = f"{paper.title}. {paper.abstract or ''}"
        return self.embed_text(text)

    def embed_chain(self, chain: CausalChain) -> np.ndarray:
        """Generate embedding for a causal chain from its trace."""
        trace = " ".join(chain.trace_pathway())
        return self.embed_text(trace)

    def add_paper(self, paper: PaperMetadata):
        """Add paper embedding to vector store."""
        if paper.embedding is None:
            paper.embedding = self.embed_paper(paper).tolist()

        self.conn.execute(
            "INSERT OR REPLACE INTO paper_embeddings (paper_id, embedding) VALUES (?, ?)",
            (str(paper.id), json.dumps(paper.embedding))
        )
        self.conn.commit()

    def add_chain(self, chain: CausalChain):
        """Add chain embedding to vector store."""
        embedding = self.embed_chain(chain)
        self.conn.execute(
            "INSERT OR REPLACE INTO chain_embeddings (chain_id, embedding) VALUES (?, ?)",
            (str(chain.id), json.dumps(embedding.tolist()))
        )
        self.conn.commit()

    def search_papers(
        self,
        query: str,
        k: int = 10,
        filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[Tuple[str, float]]:
        """Search papers by semantic similarity."""
        query_embedding = self.embed_text(query)

        if self._has_vec:
            # Use sqlite-vec for KNN search
            cursor = self.conn.execute(
                """
                SELECT paper_id, distance
                FROM paper_embeddings
                WHERE embedding MATCH ?
                ORDER BY distance
                LIMIT ?
                """,
                (json.dumps(query_embedding.tolist()), k)
            )
        else:
            # Fallback: manual cosine similarity
            cursor = self.conn.execute(
                "SELECT paper_id, embedding FROM paper_embeddings"
            )
            all_embeddings = [(row[0], np.array(json.loads(row[1]), dtype=np.float32))
                            for row in cursor.fetchall()]

            # Compute cosine similarity
            query_norm = np.linalg.norm(query_embedding)
            results = []
            for paper_id, emb in all_embeddings:
                emb_norm = np.linalg.norm(emb)
                if query_norm > 0 and emb_norm > 0:
                    similarity = np.dot(query_embedding, emb) / (query_norm * emb_norm)
                    distance = 1.0 - similarity
                    results.append((paper_id, distance))

            results.sort(key=lambda x: x[1])
            return results[:k]

        results = [(row[0], row[1]) for row in cursor.fetchall()]
        return results

    def search_chains(
        self,
        query: str,
        k: int = 10
    ) -> List[Tuple[str, float]]:
        """Search causal chains by semantic similarity."""
        query_embedding = self.embed_text(query)

        if self._has_vec:
            cursor = self.conn.execute(
                """
                SELECT chain_id, distance
                FROM chain_embeddings
                WHERE embedding MATCH ?
                ORDER BY distance
                LIMIT ?
                """,
                (json.dumps(query_embedding.tolist()), k)
            )
        else:
            # Fallback: manual cosine similarity
            cursor = self.conn.execute(
                "SELECT chain_id, embedding FROM chain_embeddings"
            )
            all_embeddings = [(row[0], np.array(json.loads(row[1]), dtype=np.float32))
                            for row in cursor.fetchall()]

            query_norm = np.linalg.norm(query_embedding)
            results = []
            for chain_id, emb in all_embeddings:
                emb_norm = np.linalg.norm(emb)
                if query_norm > 0 and emb_norm > 0:
                    similarity = np.dot(query_embedding, emb) / (query_norm * emb_norm)
                    distance = 1.0 - similarity
                    results.append((chain_id, distance))

            results.sort(key=lambda x: x[1])
            return results[:k]

        results = [(row[0], row[1]) for row in cursor.fetchall()]
        return results

    def get_paper_embedding(self, paper_id: str) -> Optional[np.ndarray]:
        """Get paper embedding by ID."""
        cursor = self.conn.execute(
            "SELECT embedding FROM paper_embeddings WHERE paper_id = ?",
            (paper_id,)
        )
        row = cursor.fetchone()
        if row:
            emb_data = row[0]
            # Handle both JSON string (fallback) and binary blob (sqlite-vec)
            if isinstance(emb_data, bytes):
                # sqlite-vec stores as binary blob - decode as float32 array
                return np.frombuffer(emb_data, dtype=np.float32)
            return np.array(json.loads(emb_data), dtype=np.float32)
        return None

    def get_chain_embedding(self, chain_id: str) -> Optional[np.ndarray]:
        """Get chain embedding by ID."""
        cursor = self.conn.execute(
            "SELECT embedding FROM chain_embeddings WHERE chain_id = ?",
            (chain_id,)
        )
        row = cursor.fetchone()
        if row:
            emb_data = row[0]
            # Handle both JSON string (fallback) and binary blob (sqlite-vec)
            if isinstance(emb_data, bytes):
                # sqlite-vec stores as binary blob - decode as float32 array
                return np.frombuffer(emb_data, dtype=np.float32)
            return np.array(json.loads(emb_data), dtype=np.float32)
        return None

    def delete_paper(self, paper_id: str):
        """Delete paper embedding."""
        self.conn.execute(
            "DELETE FROM paper_embeddings WHERE paper_id = ?",
            (paper_id,)
        )
        self.conn.commit()

    def delete_chain(self, chain_id: str):
        """Delete chain embedding."""
        self.conn.execute(
            "DELETE FROM chain_embeddings WHERE chain_id = ?",
            (chain_id,)
        )
        self.conn.commit()

    def close(self):
        """Close database connection."""
        self.conn.close()


# Global vector store instance
_vector_store: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    """Get or create global vector store instance."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store
