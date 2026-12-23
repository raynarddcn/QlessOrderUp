"""Helpers for the JSON-encoded columns.

``menu_items.dietary_flags`` and ``menu_items.allergens`` are stored as JSON
text because SQLite has no array type. These helpers keep the encoding in one
place so a malformed value can never crash a request.
"""

from __future__ import annotations

import json
from typing import Any


def loads_list(value: str | None) -> list[str]:
    """Parse a JSON list column into a list of strings."""
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return []
    if not isinstance(parsed, list):
        return []
    return [str(entry) for entry in parsed]


def dumps_list(values: list[str] | None) -> str:
    """Serialise a list of strings into a JSON list column."""
    return json.dumps(sorted({v.strip().lower() for v in (values or []) if v.strip()}))
