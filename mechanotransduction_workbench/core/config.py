"""Configuration management for the Mechanotransduction Workbench."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


@dataclass(frozen=True)
class LLMEndpoint:
    """Resolved connection details for the active LLM provider."""

    base_url: str
    api_key: str | None
    model: str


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
    ncbi_api_key: str | None = None
    ncbi_email: str | None = None
    pubmed_rate_limit: float = 3.0

    # Semantic Scholar
    semantic_scholar_api_key: str | None = None
    semantic_scholar_rate_limit: float = 10.0

    # LLM Providers
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None

    # Active LLM provider: "local" (default), "mcc", or "ollama"
    llm_provider: str = "local"

    # Local LLM (Ollama)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # Local LLM Endpoint (OpenAI-compatible, e.g. Qwen on NPU)
    llm_base_url: str = "http://127.0.0.1:50191/v1"
    llm_model: str = "qwen2.5-1.5b-instruct-qnn-npu"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 4096
    llm_timeout: float = 120.0

    # MyClaudeCode (MCC) local LLM proxy (OpenAI-compatible)
    mcc_base_url: str = "http://127.0.0.1:8082/v1"
    mcc_api_key: str | None = None
    mcc_model: str | None = None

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

    def active_llm(self) -> LLMEndpoint:
        """Resolve the active LLM provider to connection details.

        Returns the (base_url, api_key, model) for the provider selected
        by ``llm_provider``: "local" (the default OpenAI-compatible
        endpoint), "mcc" (MyClaudeCode proxy), or "ollama".
        """
        provider = self.llm_provider.strip().lower()
        if provider == "local":
            return LLMEndpoint(
                base_url=self.llm_base_url,
                api_key=None,
                model=self.llm_model,
            )
        if provider == "mcc":
            return LLMEndpoint(
                self.mcc_base_url,
                self.mcc_api_key,
                self.mcc_model or self.llm_model,
            )
        if provider == "ollama":
            return LLMEndpoint(
                base_url=self.ollama_base_url.rstrip("/") + "/v1",
                api_key=None,
                model=self.ollama_model,
            )
        raise ValueError(
            f"Unknown LLM provider: {self.llm_provider!r}. "
            "Expected one of: 'local', 'mcc', 'ollama'."
        )


# Global settings instance
settings = Settings()
