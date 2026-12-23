"""Session handling and the helpers that keep secrets out of the code."""

from __future__ import annotations

import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.types import utcnow
from app.models.user import Session as SessionRecord
from app.models.user import User

#: Name of the cookie that carries the session token.
SESSION_COOKIE = "orderup_session"


def new_session_token() -> str:
    """A cryptographically strong, opaque session token."""
    return secrets.token_urlsafe(32)


def create_session(db: Session, user: User) -> SessionRecord:
    """Open a new session for a user and return the stored record."""
    settings = get_settings()
    record = SessionRecord(
        id=new_session_token(),
        user_id=user.id,
        expires_at=utcnow() + timedelta(seconds=settings.session_max_age_seconds),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def load_session_user(db: Session, token: str | None) -> User | None:
    """Resolve a session token to its user, if the session is still valid."""
    if not token:
        return None

    record = db.scalar(select(SessionRecord).where(SessionRecord.id == token))
    if record is None or record.revoked_at is not None:
        return None
    if record.expires_at <= utcnow():
        return None

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        return None
    return user


def revoke_session(db: Session, token: str | None) -> None:
    """Invalidate a session (used by sign-out and by administrators)."""
    if not token:
        return
    record = db.scalar(select(SessionRecord).where(SessionRecord.id == token))
    if record is not None and record.revoked_at is None:
        record.revoked_at = utcnow()
        db.commit()


def revoke_user_sessions(db: Session, user_id: int) -> int:
    """Revoke every session of a user; returns how many were closed."""
    records = db.scalars(
        select(SessionRecord).where(
            SessionRecord.user_id == user_id, SessionRecord.revoked_at.is_(None)
        )
    ).all()
    now = utcnow()
    for record in records:
        record.revoked_at = now
    db.commit()
    return len(records)


def set_session_cookie(response, token: str) -> None:
    """Attach the session cookie to a response."""
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_max_age_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.public_base_url.startswith("https://"),
        path="/",
    )


def clear_session_cookie(response) -> None:
    """Remove the session cookie."""
    response.delete_cookie(SESSION_COOKIE, path="/")
