"""Shared pytest fixtures for the backend test suite."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

# Point the app at a throwaway database before anything imports the settings.
_TEST_DB = Path(tempfile.gettempdir()) / "orderup_test.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TEST_DB.as_posix()}")
os.environ.setdefault("SESSION_SECRET", "test-secret")
os.environ.setdefault("ENV", "test")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    """A TestClient bound to the FastAPI app."""
    with TestClient(app) as test_client:
        yield test_client
