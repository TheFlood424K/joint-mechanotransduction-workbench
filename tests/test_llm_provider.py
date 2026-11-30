"""Offline tests for LLM provider resolution and client auth headers.

Covers Settings.active_llm() for the local / mcc / ollama providers and
LocalQwenClient's Authorization header behavior. All HTTP is mocked via
httpx.MockTransport; no network access is required.
"""

import httpx
import pytest

from mechanotransduction_workbench.ai.extraction import ExtractionPrompt, LocalQwenClient
from mechanotransduction_workbench.core.config import Settings, settings

TOKEN = "test-proxy-token"


# ─── Settings.active_llm() ────────────────────────────────────────────────────


def test_active_llm_local():
    s = Settings(
        llm_provider="local",
        llm_base_url="http://local.test:9000/v1",
        llm_model="local-model",
    )
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://local.test:9000/v1"
    assert endpoint.api_key is None
    assert endpoint.model == "local-model"


def test_active_llm_mcc():
    s = Settings(
        llm_provider="mcc",
        mcc_base_url="http://127.0.0.1:8082/v1",
        mcc_api_key=TOKEN,
        mcc_model="mcc-model",
        llm_model="fallback-model",
    )
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:8082/v1"
    assert endpoint.api_key == TOKEN
    assert endpoint.model == "mcc-model"


def test_active_llm_mcc_model_falls_back_to_llm_model():
    s = Settings(
        llm_provider="mcc",
        mcc_api_key=TOKEN,
        mcc_model=None,
        llm_model="fallback-model",
    )
    endpoint = s.active_llm()
    assert endpoint.model == "fallback-model"
    assert endpoint.api_key == TOKEN


def test_active_llm_ollama():
    s = Settings(
        llm_provider="ollama",
        ollama_base_url="http://localhost:11434/",
        ollama_model="llama3.1:8b",
    )
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://localhost:11434/v1"
    assert endpoint.api_key is None
    assert endpoint.model == "llama3.1:8b"


def test_active_llm_unknown_provider():
    s = Settings(llm_provider="bogus")
    with pytest.raises(ValueError, match="Unknown LLM provider"):
        s.active_llm()


# ─── LocalQwenClient header behavior ──────────────────────────────────────────


def _completion_handler(captured):
    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "extracted"}}]},
        )

    return handler


def _stream_handler(captured):
    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        body = (
            'data: {"choices": [{"delta": {"content": "hi"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(
            200,
            content=body,
            headers={"Content-Type": "text/event-stream"},
        )

    return handler


def _swap_transport(client: LocalQwenClient, handler) -> LocalQwenClient:
    client.client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        timeout=10.0,
    )
    return client


async def test_client_sends_authorization_header_on_complete():
    captured = {}
    client = _swap_transport(
        LocalQwenClient(base_url="http://mcc.test/v1", model="m", api_key=TOKEN),
        _completion_handler(captured),
    )
    try:
        result = await client.complete(ExtractionPrompt(system="s", user="u"))
    finally:
        await client.close()
    assert result == "extracted"
    assert captured["authorization"] == f"Bearer {TOKEN}"


async def test_client_sends_authorization_header_on_stream():
    captured = {}
    client = _swap_transport(
        LocalQwenClient(base_url="http://mcc.test/v1", model="m", api_key=TOKEN),
        _stream_handler(captured),
    )
    try:
        chunks = [
            chunk
            async for chunk in client.stream_complete(
                ExtractionPrompt(system="s", user="u")
            )
        ]
    finally:
        await client.close()
    assert chunks == ["hi"]
    assert captured["authorization"] == f"Bearer {TOKEN}"


async def test_client_omits_authorization_header_without_key(monkeypatch):
    # Pin the global settings to the local provider so no key is resolved.
    monkeypatch.setattr(settings, "llm_provider", "local")
    monkeypatch.setattr(settings, "llm_base_url", "http://local.test/v1")
    monkeypatch.setattr(settings, "llm_model", "local-model")

    captured = {}
    client = _swap_transport(
        LocalQwenClient(),
        _completion_handler(captured),
    )
    try:
        assert client.api_key is None
        result = await client.complete(ExtractionPrompt(system="s", user="u"))
    finally:
        await client.close()
    assert result == "extracted"
    assert captured["authorization"] is None


async def test_client_resolves_mcc_defaults_from_settings(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "mcc")
    monkeypatch.setattr(settings, "mcc_base_url", "http://127.0.0.1:8082/v1")
    monkeypatch.setattr(settings, "mcc_api_key", TOKEN)
    monkeypatch.setattr(settings, "mcc_model", "mcc-model")

    client = LocalQwenClient()
    try:
        assert client.base_url == "http://127.0.0.1:8082/v1"
        assert client.model == "mcc-model"
        assert client.api_key == TOKEN
        assert client._headers()["Authorization"] == f"Bearer {TOKEN}"
    finally:
        await client.close()
