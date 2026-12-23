"""Sign-in rules: who gets which role, and how an account is created.

The role of an account is decided from its email address and the
admin-managed vendor whitelist, in the order the project spec defines:

1. an **approved vendor address** becomes a vendor,
2. an address in ``ADMIN_EMAILS`` becomes an administrator,
3. a verified address in a **consumer domain** (by default
   ``@gapp.nthu.edu.tw``) becomes a consumer,
4. anything else is **rejected** -- no account is created.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import PermissionError_
from app.db.types import utcnow
from app.models.user import StallMember, User, VendorApplication

ROLE_ADMIN = "admin"
ROLE_VENDOR = "vendor"
ROLE_CONSUMER = "consumer"


@dataclass(frozen=True)
class GoogleProfile:
    """The parts of a Google profile the app needs."""

    sub: str
    email: str
    email_verified: bool
    name: str = ""


def resolve_role(db: Session, email: str, email_verified: bool) -> str | None:
    """The role for an email address, or ``None`` when it is rejected."""
    settings = get_settings()
    normalised = (email or "").strip().lower()
    if not normalised:
        return None

    application = db.scalar(
        select(VendorApplication).where(
            VendorApplication.email == normalised,
            VendorApplication.status == "approved",
        )
    )
    if application is not None:
        return ROLE_VENDOR

    if normalised in settings.admin_email_set:
        return ROLE_ADMIN

    domain = normalised.rsplit("@", 1)[1] if "@" in normalised else ""
    if domain in settings.consumer_domain_set and email_verified:
        return ROLE_CONSUMER

    return None


def _apply_vendor_membership(db: Session, user: User, application: VendorApplication | None) -> None:
    """Attach a vendor to the stall they were approved for."""
    if application is None or application.stall_id is None:
        return
    existing = db.scalar(
        select(StallMember).where(
            StallMember.user_id == user.id, StallMember.stall_id == application.stall_id
        )
    )
    if existing is None:
        db.add(StallMember(stall_id=application.stall_id, user_id=user.id, staff_role="owner"))


def sign_in_with_google(db: Session, profile: GoogleProfile) -> User:
    """Create or refresh the account behind a Google profile."""
    email = profile.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    resolved = resolve_role(db, email, profile.email_verified)
    if resolved is None:
        if user is None:
            raise PermissionError_(
                "This account is not allowed to use OrderUp.",
                details={"reason": "email_not_allowed"},
            )
        # The account was admitted before; keep the role it already has.
        resolved = user.role

    if user is None:
        user = User(
            google_sub=profile.sub,
            email=email,
            email_verified=profile.email_verified,
            name=profile.name or email.split("@")[0],
            role=resolved,
        )
        db.add(user)
        db.flush()
    else:
        user.google_sub = profile.sub or user.google_sub
        user.email_verified = profile.email_verified or user.email_verified
        if profile.name:
            user.name = profile.name
        user.role = resolved
        user.last_login_at = utcnow()

    application = db.scalar(
        select(VendorApplication).where(VendorApplication.email == email)
    )
    if resolved == ROLE_VENDOR:
        _apply_vendor_membership(db, user, application)

    db.commit()
    db.refresh(user)
    return user


def dev_sign_in(db: Session, email: str, role: str | None = None) -> User:
    """Create or fetch a local account for the demo login.

    Only reachable when ``DEV_LOGIN_ENABLED`` is on, which the router checks.
    """
    normalised = (email or "").strip().lower()
    if not normalised or "@" not in normalised:
        raise PermissionError_("A valid email address is required.")

    if role is None:
        # The same rules as a real sign-in apply first: an approved vendor
        # address or an administrator address keeps its role.
        role = resolve_role(db, normalised, email_verified=True)
    if role is None:
        local_part = normalised.split("@")[0]
        if "admin" in local_part:
            role = ROLE_ADMIN
        elif "vendor" in local_part or "stall" in local_part:
            role = ROLE_VENDOR
        else:
            role = ROLE_CONSUMER
    if role not in {ROLE_ADMIN, ROLE_VENDOR, ROLE_CONSUMER}:
        raise PermissionError_("Unknown role.")

    user = db.scalar(select(User).where(User.email == normalised))
    if user is None:
        user = User(
            google_sub=None,
            email=normalised,
            email_verified=True,
            name=normalised.split("@")[0],
            role=role,
        )
        db.add(user)
        db.flush()
    else:
        user.role = role
    user.last_login_at = utcnow()

    # A vendor needs to be attached to the stall they were approved for,
    # whichever way they signed in.
    if role == ROLE_VENDOR:
        application = db.scalar(
            select(VendorApplication).where(VendorApplication.email == normalised)
        )
        _apply_vendor_membership(db, user, application)

    db.commit()
    db.refresh(user)
    return user


def stall_ids_for(db: Session, user: User) -> list[int]:
    """The stalls a vendor account manages."""
    rows = db.scalars(
        select(StallMember.stall_id).where(StallMember.user_id == user.id)
    ).all()
    return list(rows)
