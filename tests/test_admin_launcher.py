"""Admin launcher: scripts/start-workbench-admin.ps1 must self-elevate
through the standard Windows UAC prompt and then start the backend the
canonical way, so a workbench running as a standard user can be
restarted elevated and read MCC's .env under another user's profile.

The script cannot execute in this (non-Windows) test environment, so
these tests pin its contract points as content checks.
"""

from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "scripts"
    / "start-workbench-admin.ps1"
)


def _script() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_admin_launcher_exists():
    assert SCRIPT.is_file()


def test_admin_launcher_checks_elevation_and_relaunches_via_uac():
    text = _script()
    # Elevation check through the Windows principal, relaunch through
    # the standard UAC verb — no silent elevation path.
    assert "WindowsBuiltInRole" in text
    assert "Administrator" in text
    assert "Start-Process" in text
    assert "-Verb RunAs" in text


def test_admin_launcher_starts_backend_canonically():
    text = _script()
    assert "uv run uvicorn mechanotransduction_workbench.interface.main:app" in text


def test_admin_launcher_passes_through_arguments():
    text = _script()
    assert "ValueFromRemainingArguments" in text
    assert "@WorkbenchArgs" in text
