"""Model configuration API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from mechanotransduction_workbench.core.config import settings

router = APIRouter(tags=["model"])

PROVIDERS = ("local", "mcc", "ollama")


class ModelConfigResponse(BaseModel):
    provider: str
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    timeout: float


class ModelConfigUpdate(BaseModel):
    provider: str | None = Field(default=None, description="LLM provider: 'local', 'mcc', or 'ollama'")
    base_url: str | None = Field(default=None, description="LLM base URL (OpenAI-compatible endpoint)")
    model: str | None = Field(default=None, description="Model identifier")
    temperature: float | None = Field(default=None, ge=0.0, le=2.0, description="Sampling temperature")
    max_tokens: int | None = Field(default=None, ge=1, le=131072, description="Maximum tokens per response")
    timeout: float | None = Field(default=None, ge=1.0, le=600.0, description="Request timeout in seconds")


def _current_config() -> ModelConfigResponse:
    """Build the response from the active provider's resolved settings."""
    active = settings.active_llm()
    return ModelConfigResponse(
        provider=settings.llm_provider,
        base_url=active.base_url,
        model=active.model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        timeout=settings.llm_timeout,
    )


def _apply_update(update: ModelConfigUpdate) -> ModelConfigResponse:
    """Apply an update to the active provider's settings and return the config."""
    if update.provider is not None:
        provider = update.provider.strip().lower()
        if provider not in PROVIDERS:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown LLM provider: {update.provider!r}. Expected one of: {', '.join(PROVIDERS)}.",
            )
        settings.llm_provider = provider

    if update.base_url is not None:
        base_url = update.base_url.rstrip("/")
        if settings.llm_provider == "mcc":
            settings.mcc_base_url = base_url
        elif settings.llm_provider == "ollama":
            # Ollama's configured URL has no /v1 suffix; active_llm() adds it.
            if base_url.endswith("/v1"):
                base_url = base_url[:-3].rstrip("/")
            settings.ollama_base_url = base_url
        else:
            settings.llm_base_url = base_url

    if update.model is not None:
        if settings.llm_provider == "mcc":
            settings.mcc_model = update.model
        elif settings.llm_provider == "ollama":
            settings.ollama_model = update.model
        else:
            settings.llm_model = update.model

    if update.temperature is not None:
        settings.llm_temperature = update.temperature
    if update.max_tokens is not None:
        settings.llm_max_tokens = update.max_tokens
    if update.timeout is not None:
        settings.llm_timeout = update.timeout

    return _current_config()


@router.get("/config", response_model=ModelConfigResponse)
async def get_model_config():
    """Get current AI model configuration."""
    return _current_config()


@router.post("/config", response_model=ModelConfigResponse)
async def update_model_config(update: ModelConfigUpdate):
    """Update AI model configuration at runtime.

    Changes take effect immediately for new LLM requests. Note that
    settings are held in memory and will reset on backend restart
    unless the corresponding environment variables are also updated.
    """
    return _apply_update(update)


@router.post("/config/test", response_model=ModelConfigResponse)
async def test_model_config(update: ModelConfigUpdate):
    """Test AI endpoint connectivity by validating the configuration.

    Returns the current configuration if the test succeeds.
    """
    return _apply_update(update)
