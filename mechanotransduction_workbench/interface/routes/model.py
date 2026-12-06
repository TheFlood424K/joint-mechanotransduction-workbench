"""Model configuration API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from mechanotransduction_workbench.core.config import MCCStatus, settings

router = APIRouter(tags=["model"])

PROVIDERS = ("local", "mcc", "ollama", "auto")

# Providers whose connection details are the MCC ones. "auto" resolves to
# MCC whenever a local instance is detected, so its manual base URL / model
# / API key entries are stored as MCC settings.
MCC_PROVIDERS = ("mcc", "auto")

_MCC_STATUS_LABELS = {
    MCCStatus.READY: "connected",
    MCCStatus.NEEDS_KEY: "needs_key",
    MCCStatus.NOT_FOUND: "not_found",
}


class ModelConfigResponse(BaseModel):
    provider: str
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    timeout: float
    api_key_set: bool = Field(
        default=False,
        description="Whether the active endpoint has an API key configured (the key itself is never returned)",
    )
    mcc_status: str | None = Field(
        default=None,
        description="Local MCC detection state for the 'mcc'/'auto' providers: 'connected', 'needs_key', or 'not_found'; null when detection does not apply",
    )
    needs_manual_entry: bool = Field(
        default=False,
        description="True when no usable MCC instance was auto-detected and the base URL / API key should be entered manually",
    )
    mcc_env_blocked: bool = Field(
        default=False,
        description="True when MCC's own .env file was found but could not be read (permissions) — e.g. it lives under another Windows user's profile and the backend is not running elevated; restart via scripts/start-workbench-admin.ps1 or set MCC_ENV_FILE",
    )


class ModelConfigUpdate(BaseModel):
    provider: str | None = Field(default=None, description="LLM provider: 'local', 'mcc', 'ollama', or 'auto'")
    base_url: str | None = Field(default=None, description="LLM base URL (OpenAI-compatible endpoint)")
    model: str | None = Field(default=None, description="Model identifier")
    api_key: str | None = Field(default=None, description="API key for the provider (stored for MCC; send an empty string to clear it)")
    temperature: float | None = Field(default=None, ge=0.0, le=2.0, description="Sampling temperature")
    max_tokens: int | None = Field(default=None, ge=1, le=131072, description="Maximum tokens per response")
    timeout: float | None = Field(default=None, ge=1.0, le=600.0, description="Request timeout in seconds")


def _current_config() -> ModelConfigResponse:
    """Build the response from the active provider's resolved settings."""
    active = settings.active_llm()
    mcc_status: str | None = None
    needs_manual_entry = False
    mcc_env_blocked = False
    if settings.llm_provider in MCC_PROVIDERS:
        detection = settings.detect_mcc_instance()
        if detection is not None:
            mcc_status = _MCC_STATUS_LABELS[detection.status]
            needs_manual_entry = detection.status is not MCCStatus.READY
        mcc_env_blocked = settings.mcc_env_file_blocked
    return ModelConfigResponse(
        provider=settings.llm_provider,
        base_url=active.base_url,
        model=active.model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        timeout=settings.llm_timeout,
        api_key_set=active.api_key is not None,
        mcc_status=mcc_status,
        needs_manual_entry=needs_manual_entry,
        mcc_env_blocked=mcc_env_blocked,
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

    is_mcc = settings.llm_provider in MCC_PROVIDERS
    mcc_details_entered = False

    if update.base_url is not None:
        base_url = update.base_url.rstrip("/")
        if is_mcc:
            settings.mcc_base_url = base_url
            mcc_details_entered = True
        elif settings.llm_provider == "ollama":
            # Ollama's configured URL has no /v1 suffix; active_llm() adds it.
            if base_url.endswith("/v1"):
                base_url = base_url[:-3].rstrip("/")
            settings.ollama_base_url = base_url
        else:
            settings.llm_base_url = base_url

    if update.model is not None:
        if is_mcc:
            settings.mcc_model = update.model
        elif settings.llm_provider == "ollama":
            settings.ollama_model = update.model
        else:
            settings.llm_model = update.model

    if update.api_key is not None and is_mcc:
        # An empty string clears the key. Keys for other providers are not
        # stored: their resolved endpoints never send one.
        settings.mcc_api_key = update.api_key.strip() or None
        mcc_details_entered = True

    if mcc_details_entered:
        # Manually entered connection details are explicit configuration:
        # auto-detection must not override them, and the detection cache
        # is stale now that the values changed.
        settings.note_mcc_manual_entry()

    if update.temperature is not None:
        settings.llm_temperature = update.temperature
    if update.max_tokens is not None:
        settings.llm_max_tokens = update.max_tokens
    if update.timeout is not None:
        settings.llm_timeout = update.timeout

    # Persist all LLM settings to .env so they survive server restarts
    settings.persist_llm_settings()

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
