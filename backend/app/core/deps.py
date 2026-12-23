"""FastAPI dependencies: the current user and the role guards."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import AuthError, PermissionError_
from app.core.security import SESSION_COOKIE, load_session_user
from app.db.session import get_db
from app.models.user import User


def get_optional_user(
    request: Request, db: Session = Depends(get_db)
) -> User | None:
    """The signed-in user, or ``None`` for an anonymous visitor."""
    user = load_session_user(db, request.cookies.get(SESSION_COOKIE))
    request.state.user = user
    return user


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User:
    """The signed-in user; raises 401 when there is no valid session."""
    user = get_optional_user(request, db)
    if user is None:
        raise AuthError("You need to sign in to do that.")
    return user


def require_role(role: str) -> Callable[..., User]:
    """Build a dependency that only lets a user with ``role`` through."""

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role != role:
            raise PermissionError_(f"This action requires the {role} role.")
        return user

    return _dependency


require_admin = require_role("admin")
require_vendor = require_role("vendor")
require_consumer = require_role("consumer")


def require_staff(user: User = Depends(get_current_user)) -> User:
    """A vendor or an administrator.

    The vendor endpoints are for people who run a stall; a consumer is
    refused even when they are signed in.
    """
    if user.role not in {"vendor", "admin"}:
        raise PermissionError_("This action is for vendors and administrators.")
    return user


def get_vendor_stall_ids(db: Session, user: User) -> list[int]:
    """The stalls a vendor account is allowed to manage."""
    from sqlalchemy import select

    from app.models.user import StallMember

    if user.role == "admin":
        return []
    rows = db.scalars(
        select(StallMember.stall_id).where(StallMember.user_id == user.id)
    ).all()
    return list(rows)
