#!/usr/bin/env python
"""Run all tests with coverage."""

import subprocess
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

    result = subprocess.run(cmd, cwd=Path(__file__).parent.parent, check=False)
    return result.returncode


if __name__ == "__main__":
    sys.exit(run_tests())
