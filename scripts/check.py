"""Run each release gate from the project root on Windows or Linux."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NPM = "npm.cmd" if os.name == "nt" else "npm"
COMMANDS = [
    [NPM, "run", "build"],
    [NPM, "run", "lint"],
    [sys.executable, "-m", "ruff", "check", "backend", "tests", "scripts"],
    [NPM, "run", "typecheck"],
    [sys.executable, "-m", "mypy", "backend", "scripts", "tests/test_backend.py"],
    [NPM, "test"],
    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
    [sys.executable, "scripts/browser_test.py"],
]


def main() -> int:
    for command in COMMANDS:
        print(">", " ".join(command), flush=True)
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
