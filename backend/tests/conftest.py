"""Shared pytest fixtures for the backend test suite."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

# Point the app at a throwaway database before anything imports the settings.
_TEST_DB = Path(tempfile.gettempdir()) / "orderup_test.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
os.environ["SESSION_SECRET"] = "test-secret"
os.environ["ENV"] = "test"
os.environ["DEV_LOGIN_ENABLED"] = "true"
os.environ["ADMIN_EMAILS"] = "boss@test.local"
os.environ["CONSUMER_EMAIL_DOMAINS"] = "gapp.nthu.edu.tw"

# Never let the developer's own .env leak into the tests: the Google
# credentials are cleared so the sign-in endpoints stay offline and the
# configuration branches can be exercised.
os.environ["GOOGLE_CLIENT_ID"] = ""
os.environ["GOOGLE_CLIENT_SECRET"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema() -> Iterator[None]:
    """Create the tables for the test database once per session."""
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def _clean_tables() -> Iterator[None]:
    """Empty every table after each test so the tests stay independent."""
    yield
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.exec_driver_sql(f"DELETE FROM {table.name}")


@pytest.fixture()
def client() -> Iterator[TestClient]:
    """A TestClient with its own cookie jar, so sessions do not leak."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db() -> Iterator[Session]:
    """A database session for tests that need to set data up directly."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
