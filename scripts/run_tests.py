#!/usr/bin/env python
"""Run all tests with coverage."""

import subprocess  # nosec B404 -- used only to run pytest with a fixed argv list below
import sys
from pathlib import Path


def run_tests():
    """Run pytest with coverage."""
    cmd = [
        sys.executable, "-m", "pytest",
        "tests/",
        "-v",
        "--tb=short",
        "--cov=src",
        "--cov-report=term-missing",
        "--cov-report=html:htmlcov",
    ]

    print("Running tests...")
    print(f"Command: {' '.join(cmd)}")

    result = subprocess.run(cmd, cwd=Path(__file__).parent.parent, check=False)  # nosec B603 -- argv is a fixed list (sys.executable + literals), no shell, no user input
    return result.returncode


if __name__ == "__main__":
    sys.exit(run_tests())
