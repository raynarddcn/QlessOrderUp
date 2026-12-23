#!/usr/bin/env python
"""Create the local development environment.

Idempotent: it reuses an existing virtualenv and only installs what is
missing, so it is safe to run on a freshly cloned repository or on a machine
that has been set up before.

Run it through ``mise run setup``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
if os.name != "nt":  # pragma: no cover - the team develops on Windows
    VENV_PYTHON = VENV_DIR / "bin" / "python"


def run(command: list[str], cwd: Path | None = None) -> None:
    """Run a command, streaming its output, and abort on failure."""
    printable = " ".join(command)
    print(f"==> {printable}", flush=True)
    result = subprocess.run(command, cwd=str(cwd or ROOT), check=False)
    if result.returncode != 0:
        raise SystemExit(f"Command failed ({result.returncode}): {printable}")


def ensure_venv() -> None:
    """Create the virtualenv if it is not there yet."""
    if VENV_PYTHON.exists():
        print(f"==> Reusing the existing virtualenv at {VENV_DIR}")
        return
    print("==> Creating the Python virtualenv")
    run([sys.executable, "-m", "venv", str(VENV_DIR)])


def seed_env_file() -> None:
    """Copy .env.example to .env the first time only."""
    target = ROOT / ".env"
    if target.exists():
        print("==> .env already exists, leaving it alone")
        return
    shutil.copyfile(ROOT / ".env.example", target)
    print("==> Created .env from .env.example -- fill in the secrets before using Google OAuth / LINE Pay")


def npm_command() -> list[str]:
    """The npm executable for this platform (``npm.cmd`` on Windows)."""
    return ["npm.cmd"] if os.name == "nt" else ["npm"]


def main() -> int:
    ensure_venv()
    run([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"])
    run([str(VENV_PYTHON), "-m", "pip", "install", "-r", "backend/requirements.txt"])
    run([*npm_command(), "install"], cwd=ROOT / "frontend")
    seed_env_file()
    print("\nSetup complete. Start the app with: mise run dev")
    return 0


if __name__ == "__main__":
    sys.exit(main())
