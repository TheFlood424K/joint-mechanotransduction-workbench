"""Entry point for the packaged Windows executable (mechano.exe).

PyInstaller needs a concrete script to start from; this thin launcher
hands control to the same Typer app as the ``mechano`` console script
(see ``[project.scripts]`` in pyproject.toml). The GitHub Actions
workflow in .github/workflows/build-exe.yml builds the executable
from this file.
"""

from mechanotransduction_workbench.interface.cli import app

if __name__ == "__main__":
    app()
