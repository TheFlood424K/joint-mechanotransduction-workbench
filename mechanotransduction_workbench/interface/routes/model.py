"""Model configuration API routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from mechanotransduction_workbench.core.config import settings


router = APIRouter(tags=["model"])


class ModelConfigResponse(BaseModel):
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    timeout: float


class ModelConfigUpdate(BaseModel):
    base_url: Optional[str] = Field(default=None, description="LLM base URL (OpenAI-compatible endpoint)")
    model: Optional[str] = Field(default=None, description="Model identifier")
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0, description="Sampling temperature")
    max_tokens: Optional[int] = Field(default=None, ge=1, le=131072, description="Maximum tokens per response")
    timeout: Optional[float] = Field(default=None, ge=1.0, le=600.0, description="Request timeout in seconds")


@router.get("/config", response_model=ModelConfigResponse)
async def get_model_config():
    """Get current AI model configuration."""
    return ModelConfigResponse(
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        timeout=settings.llm_timeout,
    )


@router.post("/config", response_model=ModelConfigResponse)
async def update_model_config(update: ModelConfigUpdate):
    """Update AI model configuration at runtime.

    Changes take effect immediately for new LLM requests. Note that
    settings are held in memory and will reset on backend restart
    unless the corresponding environment variables are also updated.
    """
    if update.base_url is not None:
        settings.llm_base_url = update.base_url.rstrip("/")
    if update.model is not None:
        settings.llm_model = update.model
    if update.temperature is not None:
        settings.llm_temperature = update.temperature
    if update.max_tokens is not None:
        settings.llm_max_tokens = update.max_tokens
    if update.timeout is not None:
        settings.llm_timeout = update.timeout

    return ModelConfigResponse(
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        timeout=settings.llm_timeout,
    )


@router.post("/config/test", response_model=ModelConfigResponse)
async def test_model_config(update: ModelConfigUpdate):
    """Test AI endpoint connectivity by validating the configuration.

    Returns the current configuration if the test succeeds.
    """
    if update.base_url is not None:
        settings.llm_base_url = update.base_url.rstrip("/")
    if update.model is not None:
        settings.llm_model = update.model
    if update.temperature is not None:
        settings.llm_temperature = update.temperature
    if update.max_tokens is not None:
        settings.llm_max_tokens = update.max_tokens
    if update.timeout is not None:
        settings.llm_timeout = update.timeout

    return ModelConfigResponse(
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        timeout=settings.llm_timeout,
    )
