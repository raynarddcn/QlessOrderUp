"""Shared column helpers for the ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime


def utcnow() -> datetime:
    """Current UTC time as a naive datetime.

    Every timestamp in the database is stored as naive UTC. The conversion
    happens in exactly one place so the whole application agrees on it.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def as_utc(value: datetime | None) -> datetime | None:
    """Interpret a stored naive datetime as UTC."""
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc)


#: Column type used for every timestamp in the schema.
Timestamp = DateTime
