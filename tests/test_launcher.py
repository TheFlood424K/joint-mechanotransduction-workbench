"""Packaged-executable launcher (mechano_launcher.py): a bare launch
(double-click, no arguments) must start the web UI and open the
browser, while any argument at all keeps the exact CLI behaviour.

The routing and readiness logic is tested with the server and the
browser mocked out — no test here binds a port or opens a browser.
"""

import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mechano_launcher as launcher


def test_should_launch_ui_only_for_empty_argv():
    assert launcher.should_launch_ui([]) is True
    assert launcher.should_launch_ui(["honors", "sources-stats"]) is False
    assert launcher.should_launch_ui(["--help"]) is False
    assert launcher.should_launch_ui(["serve"]) is False


def test_main_with_no_args_launches_ui_not_cli(monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "launch_ui", lambda: calls.append("ui"))
    monkeypatch.setattr(launcher, "app", lambda: calls.append("cli"))

    launcher.main([])

    assert calls == ["ui"]


def test_main_with_args_runs_cli_not_ui(monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "launch_ui", lambda: calls.append("ui"))
    monkeypatch.setattr(launcher, "app", lambda: calls.append("cli"))

    launcher.main(["honors", "sources-stats"])

    assert calls == ["cli"]


class _FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_wait_for_health_true_on_200(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, timeout=None: _FakeResponse())
    assert launcher.wait_for_health("http://127.0.0.1:8000/health", timeout=1.0) is True


def test_wait_for_health_false_after_timeout(monkeypatch):
    def _refused(url, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", _refused)
    assert launcher.wait_for_health("http://127.0.0.1:8000/health", timeout=0.3) is False


def test_open_browser_when_ready_opens_base_url(monkeypatch):
    opened = []
    monkeypatch.setattr(launcher, "wait_for_health", lambda url, timeout=30.0: True)
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)

    launcher.open_browser_when_ready("http://127.0.0.1:8000")

    assert opened == ["http://127.0.0.1:8000"]


def test_open_browser_when_ready_skips_browser_if_server_never_answers(monkeypatch):
    opened = []
    monkeypatch.setattr(launcher, "wait_for_health", lambda url, timeout=30.0: False)
    monkeypatch.setattr(launcher.webbrowser, "open", opened.append)

    launcher.open_browser_when_ready("http://127.0.0.1:8000")

    assert opened == []


def test_launch_ui_serves_fastapi_app_on_settings_host_port(monkeypatch):
    import uvicorn

    from mechanotransduction_workbench.core.config import settings
    from mechanotransduction_workbench.interface.main import app as web_app

    served = {}
    browser_targets = []

    def _fake_run(app, host, port, reload):
        served.update(app=app, host=host, port=port, reload=reload)

    monkeypatch.setattr(uvicorn, "run", _fake_run)
    monkeypatch.setattr(launcher, "open_browser_when_ready", browser_targets.append)

    launcher.launch_ui()

    assert served["app"] is web_app
    assert served["host"] == settings.host
    assert served["port"] == settings.port
    assert served["reload"] is False
    assert browser_targets == [f"http://{settings.host}:{settings.port}"]
