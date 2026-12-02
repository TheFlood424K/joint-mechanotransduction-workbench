"""Settings panel wiring: the dashboard AI section must talk to /api/model/config.

These tests read the served static assets and pin the contract points of
the wiring (endpoint path, api client methods, panel element ids, and the
literal MCC status strings), so the UI cannot silently drift back to the
localStorage-only provider fields it used before.
"""

from pathlib import Path

STATIC_DIR = (
    Path(__file__).resolve().parent.parent
    / "mechanotransduction_workbench"
    / "interface"
    / "static"
)


def _read(name: str) -> str:
    return (STATIC_DIR / name).read_text(encoding="utf-8")


def test_api_client_exposes_model_config():
    api_js = _read("api.js")
    assert "getModelConfig()" in api_js
    assert "updateModelConfig(update)" in api_js
    assert api_js.count("'/model/config'") == 2  # GET and POST


def test_settings_panel_has_ai_provider_elements():
    ui_js = _read("ui.js")
    for element_id in (
        "setting-ai-provider",
        "setting-ai-status",
        "setting-mcc-status",
        "setting-ai-manual-note",
        "setting-mcc-env-blocked",
        "setting-ai-base-url",
        "setting-ai-model",
        "setting-ai-api-key",
        "setting-ai-key-hint",
        "setting-ai-save",
        "setting-ai-save-status",
    ):
        assert f'id="{element_id}"' in ui_js, element_id


def test_settings_panel_uses_model_config_api():
    ui_js = _read("ui.js")
    assert "api.getModelConfig()" in ui_js
    assert "api.updateModelConfig(" in ui_js


def test_settings_panel_mcc_status_strings():
    ui_js = _read("ui.js")
    assert "MCC: connected" in ui_js
    assert "MCC: found — needs an API key" in ui_js
    assert "MCC: not found — enter details manually" in ui_js


def test_settings_panel_mcc_env_blocked_hint():
    ui_js = _read("ui.js")
    # When /api/model/config reports mcc_env_blocked (MCC's .env found
    # but unreadable), the panel shows the admin-launcher hint and
    # renderModelConfig toggles it from the response field.
    assert "MCC settings file found but not readable" in ui_js
    assert "scripts/start-workbench-admin.ps1" in ui_js
    assert "MCC_ENV_FILE" in ui_js
    assert "config.mcc_env_blocked" in ui_js


def test_settings_panel_never_prefills_api_key():
    ui_js = _read("ui.js")
    # The key input renders empty and renderModelConfig clears it; the old
    # localStorage-backed fields (which pre-filled the key) are gone.
    assert 'id="setting-ai-api-key" value=""' in ui_js
    assert 'id="setting-model"' not in ui_js
    assert 'id="setting-api-key"' not in ui_js
    assert "state.settings.apiKey" not in ui_js


def test_dashboard_connection_field_kept():
    # The workbench server URL is a separate browser-side setting and must
    # remain in the panel, bound to localStorage as before.
    ui_js = _read("ui.js")
    assert 'id="setting-api-endpoint"' in ui_js
    assert "state.settings.apiEndpoint" in ui_js
