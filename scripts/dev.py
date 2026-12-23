#!/usr/bin/env python
"""Run the FastAPI backend and the Vite dev server together.

Both processes are started as children of this script, so Ctrl+C stops the
whole development environment in one go.

Run it through ``mise run dev``.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
if os.name != "nt":  # pragma: no cover - the team develops on Windows
    VENV_PYTHON = VENV_DIR / "bin" / "python"

API_URL = "http://127.0.0.1:8000"
WEB_URL = "http://127.0.0.1:5173"


def start_api() -> subprocess.Popen:
    """Start uvicorn with autoreload."""
    print("==> FastAPI  ->", API_URL, flush=True)
    return subprocess.Popen(
        [
            str(VENV_PYTHON),
            "-m",
            "uvicorn",
            "app.main:app",
            "--reload",
            "--port",
            "8000",
        ],
        cwd=str(ROOT / "backend"),
    )


def start_web() -> subprocess.Popen:
    """Start the Vite dev server."""
    npm = "npm.cmd" if os.name == "nt" else "npm"
    print("==> Vite     ->", WEB_URL, flush=True)
    return subprocess.Popen([npm, "run", "dev"], cwd=str(ROOT / "frontend"))


def main() -> int:
    if not VENV_PYTHON.exists():
        print("Virtualenv missing. Run: mise run setup", file=sys.stderr)
        return 1

    processes = [start_api(), start_web()]
    print("\nBoth servers are running. Press Ctrl+C to stop.\n", flush=True)

    try:
        while True:
            for process in processes:
                if process.poll() is not None:
                    print(f"==> A server exited with code {process.returncode}; stopping the other.", flush=True)
                    return process.returncode or 0
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n==> Stopping servers", flush=True)
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                try:
                    if os.name == "nt":
                        process.send_signal(signal.CTRL_BREAK_EVENT)
                    else:
                        process.terminate()
                except OSError:
                    process.kill()
        deadline = time.time() + 10
        for process in processes:
            remaining = max(deadline - time.time(), 0.1)
            try:
                process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    sys.exit(main())
