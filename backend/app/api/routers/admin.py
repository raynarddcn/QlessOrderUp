"""Administrator endpoints.

The administrator creates canteens and stalls, approves vendor accounts,
lifts cash bans and undoes mistaken no-shows.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.core.errors import ConflictError, NotFoundError
from app.db.session import get_db
from app.db.types import utcnow
from app.models.support import AuditLog
from app.models.user import User, VendorApplication
from app.services import audit

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class VendorApplicationCreate(BaseModel):
    """Request body for adding an address to the vendor whitelist."""

    email: str = Field(..., max_length=255)
    stall_id: int | None = None
    note: str = ""


class VendorApplicationUpdate(BaseModel):
    """Body for approving, rejecting or reassigning a vendor."""

    status: str = Field(..., pattern="^(pending|approved|rejected)$")
    stall_id: int | None = None
    note: str = ""


def _serialize(application: VendorApplication) -> dict:
    return {
        "id": application.id,
        "email": application.email,
        "stall_id": application.stall_id,
        "status": application.status,
        "note": application.note,
        "reviewed_by": application.reviewed_by,
        "reviewed_at": application.reviewed_at.isoformat() if application.reviewed_at else None,
        "created_at": application.created_at.isoformat() if application.created_at else None,
    }


@router.get("/vendor-applications")
def list_vendor_applications(db: Session = Depends(get_db)) -> list[dict]:
    """Every vendor application, newest first."""
    applications = db.scalars(
        select(VendorApplication).order_by(VendorApplication.created_at.desc())
    ).all()
    return [_serialize(application) for application in applications]


@router.post("/vendor-applications", status_code=201)
def create_vendor_application(
    payload: VendorApplicationCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Put an address on the vendor whitelist."""
    email = payload.email.strip().lower()
    existing = db.scalar(select(VendorApplication).where(VendorApplication.email == email))
    if existing is not None:
        raise ConflictError("That address is already on the vendor list.")

    application = VendorApplication(
        email=email,
        stall_id=payload.stall_id,
        status="pending",
        note=payload.note,
    )
    db.add(application)
    db.commit()
    db.refresh(application)

    audit.record(
        db,
        admin.id,
        "vendor_application.created",
        target_type="vendor_application",
        target_id=application.id,
        detail={"email": email},
    )
    return _serialize(application)


@router.patch("/vendor-applications/{application_id}")
def update_vendor_application(
    application_id: int,
    payload: VendorApplicationUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Approve, reject or reassign a vendor application."""
    application = db.get(VendorApplication, application_id)
    if application is None:
        raise NotFoundError("Vendor application not found.")

    application.status = payload.status
    application.note = payload.note or application.note
    application.reviewed_by = admin.id
    application.reviewed_at = utcnow()
    if payload.stall_id is not None:
        application.stall_id = payload.stall_id
    db.commit()
    db.refresh(application)

    audit.record(
        db,
        admin.id,
        f"vendor_application.{payload.status}",
        target_type="vendor_application",
        target_id=application.id,
        detail={"email": application.email, "stall_id": application.stall_id},
    )
    return _serialize(application)


@router.get("/users")
def list_users(db: Session = Depends(get_db)) -> list[dict]:
    """Every account, for the administrator's overview."""
    users = db.scalars(select(User).order_by(User.created_at)).all()
    return [
        {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "cash_banned": user.cash_banned,
            "no_show_count": user.no_show_count,
            "is_active": user.is_active,
        }
        for user in users
    ]


@router.get("/audit-log")
def audit_log(db: Session = Depends(get_db), limit: int = 50) -> list[dict]:
    """The most recent administrative actions."""
    entries = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": entry.id,
            "actor_user_id": entry.actor_user_id,
            "action": entry.action,
            "target_type": entry.target_type,
            "target_id": entry.target_id,
            "detail": entry.detail,
            "created_at": entry.created_at.isoformat() if entry.created_at else None,
        }
        for entry in entries
    ]
