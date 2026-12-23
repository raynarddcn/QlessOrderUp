"""Audit trail for administrative actions."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.support import AuditLog


def record(
    db: Session,
    actor_user_id: int | None,
    action: str,
    *,
    target_type: str = "",
    target_id: str | int = "",
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    """Write one entry to the audit log."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        detail=json.dumps(detail or {}, ensure_ascii=False),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
