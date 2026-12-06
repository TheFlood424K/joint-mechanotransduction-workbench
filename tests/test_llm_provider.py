"""Offline tests for LLM provider resolution and client auth headers.

Covers Settings.active_llm() for the local / mcc / ollama providers and
MCCClient's Authorization header behavior. All HTTP is mocked via
httpx.MockTransport; no network access is required.
"""

from pathlib import Path

import httpx
import pytest

from mechanotransduction_workbench.ai.extraction import ExtractionPrompt, MCCClient
from mechanotransduction_workbench.core import config as config_module
from mechanotransduction_workbench.core.config import (
    MCCDetection,
    MCCStatus,
    Settings,
    detect_mcc,
    is_windows_admin,
    load_mcc_env_key,
    mcc_env_file_candidates,
    probe_mcc_env_key,
    settings,
)
from mechanotransduction_workbench.interface.routes import model as model_routes
from mechanotransduction_workbench.interface.routes.model import ModelConfigUpdate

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


def test_active_llm_mcc_model_falls_back_to_llm_model(tmp_path):
    s = Settings(
        llm_provider="mcc",
        mcc_api_key=TOKEN,
        mcc_model=None,
        llm_model="fallback-model",
        mcc_env_file=str(tmp_path / "nonexistent.env"),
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


# ─── MCCClient header behavior ──────────────────────────────────────────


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


def _swap_transport(client: MCCClient, handler) -> MCCClient:
    client.client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        timeout=10.0,
    )
    return client


async def test_client_sends_authorization_header_on_complete():
    captured = {}
    client = _swap_transport(
        MCCClient(base_url="http://mcc.test/v1", model="m", api_key=TOKEN),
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
        MCCClient(base_url="http://mcc.test/v1", model="m", api_key=TOKEN),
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
        MCCClient(),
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

    client = MCCClient()
    try:
        assert client.base_url == "http://127.0.0.1:8082/v1"
        assert client.model == "mcc-model"
        assert client.api_key == TOKEN
        assert client._headers()["Authorization"] == f"Bearer {TOKEN}"
    finally:
        await client.close()


# ─── MCC auto-detection (detect_mcc) ──────────────────────────────────────────


def _detect_with(handler, **kwargs):
    return detect_mcc(transport=httpx.MockTransport(handler), **kwargs)


def test_detect_mcc_ready_reports_first_model():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"data": [{"id": "claude-a"}, {"id": "claude-b"}]}
        )

    result = _detect_with(handler, base_url="http://127.0.0.1:9999/v1")
    assert result.status is MCCStatus.READY
    assert result.base_url == "http://127.0.0.1:9999/v1"
    assert result.model == "claude-a"


def test_detect_mcc_sends_configured_api_key():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        return httpx.Response(200, json={"data": []})

    result = _detect_with(
        handler, base_url="http://127.0.0.1:9999/v1", api_key=TOKEN
    )
    assert result.status is MCCStatus.READY
    assert result.model is None
    assert captured["authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize("status_code", [401, 403])
def test_detect_mcc_needs_key_on_auth_rejection(status_code):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"error": "unauthorized"})

    result = _detect_with(handler, base_url="http://127.0.0.1:9999/v1")
    assert result.status is MCCStatus.NEEDS_KEY
    assert result.base_url == "http://127.0.0.1:9999/v1"
    assert result.model is None


def test_detect_mcc_not_found_on_connect_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    result = _detect_with(handler, base_url="http://127.0.0.1:9999/v1")
    assert result.status is MCCStatus.NOT_FOUND
    assert result.base_url is None


def test_detect_mcc_not_found_on_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    result = _detect_with(handler, base_url="http://127.0.0.1:9999/v1")
    assert result.status is MCCStatus.NOT_FOUND


def test_detect_mcc_falls_through_to_default_candidate():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.port == 9999:
            raise httpx.ConnectError("connection refused", request=request)
        return httpx.Response(200, json={"data": [{"id": "default-model"}]})

    result = _detect_with(handler, base_url="http://127.0.0.1:9999/v1")
    assert result.status is MCCStatus.READY
    assert result.base_url == "http://127.0.0.1:8082/v1"
    assert result.model == "default-model"


def test_detect_mcc_not_applicable_for_remote_base_url():
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("remote configurations must not be probed")

    result = _detect_with(handler, base_url="http://192.168.1.10:8082/v1")
    assert result is None


# ─── Provider resolution with detection ───────────────────────────────────────


def _patch_detection(monkeypatch, result):
    monkeypatch.setattr(
        config_module, "detect_mcc", lambda base_url=None, api_key=None: result
    )


def _detection(status, base_url=None, model=None):
    return MCCDetection(status=status, base_url=base_url, model=model, detail="")


def test_active_llm_mcc_autodetects_ready_instance(monkeypatch, tmp_path):
    _patch_detection(
        monkeypatch,
        _detection(MCCStatus.READY, "http://127.0.0.1:8082/v1", "detected-model"),
    )
    s = Settings(llm_provider="mcc", llm_model="fallback-model", mcc_env_file=str(tmp_path / "nonexistent.env"), _env_file=None)
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:8082/v1"
    assert endpoint.model == "detected-model"
    assert endpoint.api_key is None


def test_active_llm_mcc_needs_key_uses_detected_base(monkeypatch, tmp_path):
    _patch_detection(
        monkeypatch, _detection(MCCStatus.NEEDS_KEY, "http://127.0.0.1:8082/v1")
    )
    s = Settings(llm_provider="mcc", mcc_base_url="http://127.0.0.1:9999/v1", mcc_env_file=str(tmp_path / "nonexistent.env"), _env_file=None)
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:8082/v1"
    assert endpoint.api_key is None


def test_active_llm_mcc_not_found_keeps_configured_endpoint(monkeypatch, tmp_path):
    _patch_detection(monkeypatch, _detection(MCCStatus.NOT_FOUND))
    s = Settings(llm_provider="mcc", llm_model="fallback-model", mcc_env_file=str(tmp_path / "nonexistent.env"), _env_file=None)
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:8082/v1"
    assert endpoint.model == "fallback-model"
    assert endpoint.api_key is None


def test_active_llm_mcc_explicit_config_skips_detection(monkeypatch):
    def forbidden(**kwargs):
        raise AssertionError("detection must not run with explicit config")

    monkeypatch.setattr(config_module, "detect_mcc", forbidden)
    s = Settings(
        llm_provider="mcc",
        mcc_base_url="http://127.0.0.1:7000/v1",
        mcc_api_key=TOKEN,
        mcc_model="explicit-model",
    )
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:7000/v1"
    assert endpoint.api_key == TOKEN
    assert endpoint.model == "explicit-model"


def test_active_llm_auto_uses_detected_mcc(monkeypatch, tmp_path):
    _patch_detection(
        monkeypatch,
        _detection(MCCStatus.READY, "http://127.0.0.1:8082/v1", "detected-model"),
    )
    s = Settings(llm_provider="auto", llm_model="local-model", mcc_env_file=str(tmp_path / "nonexistent.env"), _env_file=None)
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:8082/v1"
    assert endpoint.model == "detected-model"


def test_active_llm_auto_falls_back_to_local(monkeypatch, tmp_path):
    _patch_detection(monkeypatch, _detection(MCCStatus.NOT_FOUND))
    s = Settings(
        llm_provider="auto",
        llm_base_url="http://local.test:9000/v1",
        llm_model="local-model",
        mcc_env_file=str(tmp_path / "nonexistent.env"),
        _env_file=None,
    )
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://local.test:9000/v1"
    assert endpoint.model == "local-model"
    assert endpoint.api_key is None


def test_active_llm_auto_explicit_key_skips_detection(monkeypatch):
    def forbidden(**kwargs):
        raise AssertionError("detection must not run with explicit config")

    monkeypatch.setattr(config_module, "detect_mcc", forbidden)
    s = Settings(llm_provider="auto", mcc_api_key=TOKEN, mcc_model="mcc-model", _env_file=None)
    endpoint = s.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:8082/v1"
    assert endpoint.api_key == TOKEN
    assert endpoint.model == "mcc-model"


# ─── /model/config MCC state and manual entry ─────────────────────────────────


@pytest.fixture
def pin_global_settings(monkeypatch, tmp_path):
    """Pin the global settings singleton's fields for a route test.

    Private attributes are set and restored directly: they live in
    ``__pydantic_private__``, where monkeypatch cannot track them (its
    undo would delete them and corrupt the singleton for later tests).
    """
    saved_private: dict = {}
    nonexistent_env = str(tmp_path / "nonexistent.env")

    def pin(**attrs):
        values = {
            "llm_provider": "local",
            "llm_base_url": "http://local.test/v1",
            "llm_model": "local-model",
            "mcc_base_url": "http://127.0.0.1:8082/v1",
            "mcc_api_key": None,
            "mcc_model": None,
            "mcc_env_file": nonexistent_env,
            "_mcc_manual_entry": False,
            "_mcc_detection_cache": None,
            "_mcc_env_key_loaded": False,
            "_mcc_env_key": None,
            "_mcc_env_blocked": False,
            "_mcc_env_values": None,
        }
        values.update(attrs)
        for name, value in values.items():
            if name.startswith("_"):
                if name not in saved_private:
                    saved_private[name] = settings.__pydantic_private__.get(name)
                setattr(settings, name, value)
            else:
                monkeypatch.setattr(settings, name, value)

    yield pin

    for name, value in saved_private.items():
        setattr(settings, name, value)


def test_model_config_reports_mcc_not_found(monkeypatch, pin_global_settings):
    pin_global_settings(llm_provider="mcc")
    _patch_detection(monkeypatch, _detection(MCCStatus.NOT_FOUND))

    response = model_routes._current_config()
    assert response.provider == "mcc"
    assert response.mcc_status == "not_found"
    assert response.needs_manual_entry is True
    assert response.api_key_set is False


def test_model_config_reports_mcc_needs_key(monkeypatch, pin_global_settings):
    pin_global_settings(llm_provider="mcc")
    _patch_detection(
        monkeypatch, _detection(MCCStatus.NEEDS_KEY, "http://127.0.0.1:8082/v1")
    )

    response = model_routes._current_config()
    assert response.mcc_status == "needs_key"
    assert response.needs_manual_entry is True
    assert response.base_url == "http://127.0.0.1:8082/v1"


def test_model_config_reports_mcc_connected(monkeypatch, pin_global_settings):
    pin_global_settings(llm_provider="mcc")
    _patch_detection(
        monkeypatch,
        _detection(MCCStatus.READY, "http://127.0.0.1:8082/v1", "detected-model"),
    )

    response = model_routes._current_config()
    assert response.mcc_status == "connected"
    assert response.needs_manual_entry is False
    assert response.model == "detected-model"


def test_model_config_local_provider_has_no_mcc_state(monkeypatch, pin_global_settings):
    pin_global_settings(llm_provider="local")

    def forbidden(**kwargs):
        raise AssertionError("detection must not run for the local provider")

    monkeypatch.setattr(config_module, "detect_mcc", forbidden)
    response = model_routes._current_config()
    assert response.mcc_status is None
    assert response.needs_manual_entry is False
    assert response.api_key_set is False


def test_model_config_manual_entry_is_stored_and_used(monkeypatch, pin_global_settings):
    pin_global_settings(llm_provider="local")
    _patch_detection(
        monkeypatch,
        _detection(MCCStatus.READY, "http://127.0.0.1:9999/v1", "manual-model"),
    )

    response = model_routes._apply_update(
        ModelConfigUpdate(
            provider="mcc",
            base_url="http://127.0.0.1:9999/v1",
            api_key="manual-key",
        )
    )
    assert settings.llm_provider == "mcc"
    assert settings.mcc_base_url == "http://127.0.0.1:9999/v1"
    assert settings.mcc_api_key == "manual-key"
    assert response.base_url == "http://127.0.0.1:9999/v1"
    assert response.api_key_set is True
    assert response.mcc_status == "connected"
    assert response.needs_manual_entry is False

    endpoint = settings.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:9999/v1"
    assert endpoint.api_key == "manual-key"


def test_model_config_auto_manual_entry_uses_mcc_settings(monkeypatch, pin_global_settings):
    pin_global_settings(llm_provider="auto")
    _patch_detection(monkeypatch, _detection(MCCStatus.NOT_FOUND))

    response = model_routes._apply_update(
        ModelConfigUpdate(base_url="http://127.0.0.1:9999/v1", api_key="auto-key")
    )
    assert settings.mcc_base_url == "http://127.0.0.1:9999/v1"
    assert settings.mcc_api_key == "auto-key"
    assert response.provider == "auto"
    assert response.api_key_set is True
    assert settings.active_llm().base_url == "http://127.0.0.1:9999/v1"



# ─── MCC API key from MCC's own .env file ─────────────────────────────────────

MCC_ENV_KEY = "dummy-key-from-mcc-env-file"


def _write_mcc_env(tmp_path, contents: str) -> Path:
    env_file = tmp_path / "mcc.env"
    env_file.write_text(contents, encoding="utf-8")
    return env_file


def _clean_mcc_env(monkeypatch):
    for name in ("MCC_API_KEY", "MCC_BASE_URL", "MCC_MODEL", "MCC_ENV_FILE", "LLM_PROVIDER"):
        monkeypatch.delenv(name, raising=False)


def test_mcc_env_candidates_windows_search_admin_profile_first(tmp_path):
    admin_home = tmp_path / "ADMIN_malex"
    user_home = tmp_path / "malex"
    candidates = mcc_env_file_candidates(homes=[admin_home, user_home], windows=True)

    assert candidates[0] == admin_home / ".mcc/.env"
    assert admin_home / "AppData/Local/MyClaudeCode/.env" in candidates
    assert admin_home / "AppData/Roaming/MCC/.env" in candidates
    assert user_home / ".config/mcc/.env" in candidates
    # Every ADMIN_malex candidate is searched before any malex one.
    first_user_idx = next(
        i for i, p in enumerate(candidates) if str(p).startswith(str(user_home))
    )
    assert all(
        str(p).startswith(str(admin_home)) for p in candidates[:first_user_idx]
    )


def test_mcc_env_candidates_override_is_the_only_candidate(tmp_path):
    target = tmp_path / "custom.env"
    assert mcc_env_file_candidates(str(target)) == [target]


def test_load_mcc_env_key_found_and_alternate_names(tmp_path):
    primary = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    assert load_mcc_env_key(candidates=[primary]) == MCC_ENV_KEY

    alternate = _write_mcc_env(tmp_path, "MCC_TOKEN=alt-dummy-key\n")
    assert load_mcc_env_key(candidates=[alternate]) == "alt-dummy-key"


def test_load_mcc_env_key_missing_file_and_wrong_variable(tmp_path):
    missing = tmp_path / "does-not-exist.env"
    assert load_mcc_env_key(candidates=[missing]) is None

    wrong = _write_mcc_env(tmp_path, "UNRELATED_SETTING=not-a-key\n")
    assert load_mcc_env_key(candidates=[wrong]) is None


def test_settings_reads_key_from_mcc_env_file(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    # Use env_file=None to avoid reading the project's .env which has MCC_API_KEY=
    s = Settings(llm_provider="mcc", mcc_env_file=str(env_file), _env_file=None)

    assert s.mcc_api_key is None  # nothing configured directly
    assert s.mcc_env_file_key() == MCC_ENV_KEY
    endpoint = s.active_llm()
    assert endpoint.api_key == MCC_ENV_KEY


def test_mcc_env_key_sent_as_bearer_in_detection(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    s = Settings(
        llm_provider="mcc",
        mcc_base_url="http://127.0.0.1:9999/v1",
        mcc_env_file=str(env_file),
        _env_file=None,
    )

    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        if captured["authorization"] != f"Bearer {MCC_ENV_KEY}":
            return httpx.Response(401, json={"error": "unauthorized"})
        return httpx.Response(200, json={"data": [{"id": "protected-model"}]})

    real_detect = config_module.detect_mcc
    monkeypatch.setattr(
        config_module,
        "detect_mcc",
        lambda base_url=None, api_key=None: real_detect(
            base_url, api_key, transport=httpx.MockTransport(handler)
        ),
    )

    result = s.detect_mcc_instance()
    assert result.status is MCCStatus.READY
    assert result.model == "protected-model"
    assert captured["authorization"] == f"Bearer {MCC_ENV_KEY}"


def test_model_config_api_key_set_from_mcc_env_file(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    monkeypatch.setattr(model_routes, "settings", fresh)
    _patch_detection(
        monkeypatch,
        _detection(MCCStatus.READY, "http://127.0.0.1:8082/v1", "detected-model"),
    )

    response = model_routes._current_config()
    assert response.api_key_set is True
    # The key value itself must never appear in a response payload.
    assert MCC_ENV_KEY not in response.model_dump_json()


def test_mcc_env_file_missing_keeps_needs_key_behavior(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    fresh = Settings(
        llm_provider="mcc", mcc_env_file=str(tmp_path / "absent.env")
    )
    assert fresh.effective_mcc_api_key() is None
    monkeypatch.setattr(model_routes, "settings", fresh)
    _patch_detection(
        monkeypatch, _detection(MCCStatus.NEEDS_KEY, "http://127.0.0.1:8082/v1")
    )

    response = model_routes._current_config()
    assert response.api_key_set is False
    assert response.mcc_status == "needs_key"
    assert response.needs_manual_entry is True


def test_mcc_env_file_utf16_still_yields_key(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = tmp_path / ".env"
    env_file.write_bytes(f"MCC_API_KEY={MCC_ENV_KEY}\n".encode("utf-16"))
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    assert fresh.effective_mcc_api_key() == MCC_ENV_KEY


def test_mcc_env_file_anthropic_api_key_is_not_the_client_token(tmp_path, monkeypatch):
    # In MCC's .env, ANTHROPIC_API_KEY is MCC's upstream Anthropic
    # provider key — a different credential that a client must never
    # present to the proxy. Alone, it yields no client token.
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"ANTHROPIC_API_KEY={MCC_ENV_KEY}\n")
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    assert fresh.effective_mcc_api_key() is None


def test_mcc_env_file_anthropic_auth_token_yields_key(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"ANTHROPIC_AUTH_TOKEN={MCC_ENV_KEY}\n")
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    assert fresh.effective_mcc_api_key() == MCC_ENV_KEY


def test_mcc_env_file_auth_token_wins_over_upstream_key(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(
        tmp_path,
        f"ANTHROPIC_API_KEY=upstream-key\nANTHROPIC_AUTH_TOKEN={MCC_ENV_KEY}\n",
    )
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    assert fresh.effective_mcc_api_key() == MCC_ENV_KEY


def test_mcc_env_file_port_and_model_are_followed(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(
        tmp_path,
        f"ANTHROPIC_AUTH_TOKEN={MCC_ENV_KEY}\nPORT=9999\nMODEL=env-model\n",
    )
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    endpoint = fresh.active_llm()
    assert endpoint.base_url == "http://127.0.0.1:9999/v1"
    assert endpoint.model == "env-model"
    assert endpoint.api_key == MCC_ENV_KEY


def test_mcc_config_dir_env_var_is_first_candidate(tmp_path, monkeypatch):
    monkeypatch.setenv("MCC_CONFIG_DIR", str(tmp_path))
    candidates = mcc_env_file_candidates(homes=[tmp_path / "home"], windows=False)
    assert candidates[0] == tmp_path / ".env"


def test_mcc_env_file_openai_key_name_yields_key(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"OPENAI_API_KEY={MCC_ENV_KEY}\n")
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    assert fresh.effective_mcc_api_key() == MCC_ENV_KEY


def test_process_env_key_takes_precedence_over_mcc_env_file(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    monkeypatch.setenv("MCC_API_KEY", "key-from-process-env")
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")

    s = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    assert s.effective_mcc_api_key() == "key-from-process-env"
    assert s.active_llm().api_key == "key-from-process-env"


def test_manual_entry_takes_precedence_over_mcc_env_file(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    monkeypatch.setattr(model_routes, "settings", fresh)
    _patch_detection(monkeypatch, _detection(MCCStatus.NOT_FOUND))

    response = model_routes._apply_update(ModelConfigUpdate(api_key="manual-key"))
    assert fresh.mcc_api_key == "manual-key"
    assert fresh.effective_mcc_api_key() == "manual-key"
    assert response.api_key_set is True


# ─── MCC .env blocked state (found but unreadable) and elevation ─────────────


def _deny_reads(monkeypatch, denied: Path):
    """Make Path reads raise PermissionError for one path only.

    Simulates Windows ACLs denying a read of MCC's .env under another
    user's profile — chmod tricks do not work for this because the test
    process may run as a user who can read anything. Both read_text and
    read_bytes are patched: the production reader uses read_bytes so it
    can sniff the file encoding before decoding.
    """
    real_read_text = Path.read_text
    real_read_bytes = Path.read_bytes

    def fake_read_text(self, *args, **kwargs):
        if self == denied:
            raise PermissionError(13, "Access is denied")
        return real_read_text(self, *args, **kwargs)

    def fake_read_bytes(self, *args, **kwargs):
        if self == denied:
            raise PermissionError(13, "Access is denied")
        return real_read_bytes(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_read_text)
    monkeypatch.setattr(Path, "read_bytes", fake_read_bytes)


def test_probe_mcc_env_key_reports_blocked_file(tmp_path, monkeypatch):
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    _deny_reads(monkeypatch, env_file)

    result = probe_mcc_env_key(candidates=[env_file])
    assert result.key is None
    assert result.blocked is True
    # The plain loader keeps its old contract: no key, no exception.
    assert load_mcc_env_key(candidates=[env_file]) is None


def test_probe_mcc_env_key_blocked_candidate_does_not_stop_search(
    tmp_path, monkeypatch
):
    blocked = tmp_path / "blocked.env"
    blocked.write_text("MCC_API_KEY=unreachable-key\n", encoding="utf-8")
    readable = tmp_path / "readable.env"
    readable.write_text(f"MCC_API_KEY={MCC_ENV_KEY}\n", encoding="utf-8")
    _deny_reads(monkeypatch, blocked)

    result = probe_mcc_env_key(candidates=[blocked, readable])
    assert result.key == MCC_ENV_KEY
    assert result.blocked is False


def test_probe_mcc_env_key_missing_file_is_not_blocked(tmp_path):
    result = probe_mcc_env_key(candidates=[tmp_path / "absent.env"])
    assert result.key is None
    assert result.blocked is False


def test_settings_mcc_env_file_blocked_state(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    _deny_reads(monkeypatch, env_file)
    s = Settings(llm_provider="mcc", mcc_env_file=str(env_file))

    assert s.mcc_env_file_blocked is True
    assert s.effective_mcc_api_key() is None


def test_settings_mcc_env_file_not_blocked_when_readable(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    s = Settings(llm_provider="mcc", mcc_env_file=str(env_file))

    assert s.mcc_env_file_blocked is False
    assert s.mcc_env_file_key() == MCC_ENV_KEY


def test_model_config_reports_mcc_env_blocked(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    env_file = _write_mcc_env(tmp_path, f"MCC_API_KEY={MCC_ENV_KEY}\n")
    _deny_reads(monkeypatch, env_file)
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(env_file))
    monkeypatch.setattr(model_routes, "settings", fresh)
    _patch_detection(
        monkeypatch, _detection(MCCStatus.NEEDS_KEY, "http://127.0.0.1:8082/v1")
    )

    response = model_routes._current_config()
    assert response.mcc_env_blocked is True
    assert response.api_key_set is False
    assert response.mcc_status == "needs_key"


def test_model_config_mcc_env_not_blocked_by_default(tmp_path, monkeypatch):
    _clean_mcc_env(monkeypatch)
    fresh = Settings(llm_provider="mcc", mcc_env_file=str(tmp_path / "absent.env"))
    monkeypatch.setattr(model_routes, "settings", fresh)
    _patch_detection(monkeypatch, _detection(MCCStatus.NOT_FOUND))

    response = model_routes._current_config()
    assert response.mcc_env_blocked is False


def test_is_windows_admin_off_windows(monkeypatch):
    monkeypatch.setattr(config_module.os, "name", "posix")
    assert is_windows_admin() is False


def test_is_windows_admin_uses_windows_check(monkeypatch):
    monkeypatch.setattr(config_module.os, "name", "nt")
    monkeypatch.setattr(config_module, "_is_admin_windows", lambda: True)
    assert is_windows_admin() is True
    monkeypatch.setattr(config_module, "_is_admin_windows", lambda: False)
    assert is_windows_admin() is False


def test_is_windows_admin_swallows_check_failure(monkeypatch):
    monkeypatch.setattr(config_module.os, "name", "nt")

    def boom():
        raise RuntimeError("shell32 unavailable")

    monkeypatch.setattr(config_module, "_is_admin_windows", boom)
    assert is_windows_admin() is False
