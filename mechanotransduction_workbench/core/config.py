"""Configuration management for the Mechanotransduction Workbench."""

from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Project paths
    project_root: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent)
    data_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent / "data")

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/mechanotransduction.db"
    vector_db_path: str = "./data/vectors.db"

    # NCBI PubMed
    ncbi_api_key: Optional[str] = None
    ncbi_email: Optional[str] = None
    pubmed_rate_limit: float = 3.0

    # Semantic Scholar
    semantic_scholar_api_key: Optional[str] = None
    semantic_scholar_rate_limit: float = 10.0

    # LLM Providers
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None

    # Local LLM (Ollama)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # Local LLM Endpoint (OpenAI-compatible, e.g. Qwen on NPU)
    llm_base_url: str = "http://127.0.0.1:50191/v1"
    llm_model: str = "qwen2.5-1.5b-instruct-qnn-npu"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 4096
    llm_timeout: float = 120.0

    # Embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # Application
    log_level: str = "INFO"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure data directory exists
        self.data_dir.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
