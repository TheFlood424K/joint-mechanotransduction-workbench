"""Entry point for the packaged Windows executable (mechano.exe).

PyInstaller needs a concrete script to start from; this launcher is
that script. The GitHub Actions workflow in
.github/workflows/build-exe.yml builds the executable from this file.

Behaviour:

- Launched **with** arguments, it hands control to the same Typer app
  as the ``mechano`` console script (see ``[project.scripts]`` in
  pyproject.toml) — the CLI behaviour is unchanged.
- Launched with **no** arguments (the double-click case), it starts
  the web UI on the configured host/port, opens the default browser
  once the server answers, and serves in the foreground until stopped.
"""

from __future__ import annotations

import sys
import threading
import time
import urllib.request
import webbrowser

from mechanotransduction_workbench.interface.cli import app

# How long to keep polling for the UI server before giving up on
# opening the browser (the server itself keeps running either way).
_BROWSER_OPEN_TIMEOUT_SECONDS = 30.0


def should_launch_ui(argv: list[str]) -> bool:
    """Return True when the launcher was invoked with no arguments."""
    return not argv


def wait_for_health(health_url: str, timeout: float = _BROWSER_OPEN_TIMEOUT_SECONDS) -> bool:
    """Poll ``health_url`` until it returns HTTP 200 or ``timeout`` passes."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            with urllib.request.urlopen(health_url, timeout=2) as response:
                if response.status == 200:
                    return True
        except OSError:
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.25)


def open_browser_when_ready(base_url: str) -> None:
    """Open the default browser at ``base_url`` once /health answers."""
    if wait_for_health(f"{base_url}/health"):
        webbrowser.open(base_url)


def launch_ui() -> None:
    """Start the web UI in the foreground; open the browser when it is up."""
    import uvicorn

    from mechanotransduction_workbench.core.config import settings
    from mechanotransduction_workbench.interface.main import app as web_app

    base_url = f"http://{settings.host}:{settings.port}"
    print(f"Starting the workbench UI at {base_url} (Ctrl+C to stop)")
    browser_thread = threading.Thread(
        target=open_browser_when_ready,
        args=(base_url,),
        daemon=True,
    )
    browser_thread.start()
    uvicorn.run(web_app, host=settings.host, port=settings.port, reload=False)


def main(argv: list[str] | None = None) -> None:
    """Route a bare launch to the web UI; anything else goes to the CLI."""
    args = list(sys.argv[1:] if argv is None else argv)
    if should_launch_ui(args):
        launch_ui()
    else:
        app()


if __name__ == "__main__":
    main()
