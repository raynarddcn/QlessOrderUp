"""Administrator endpoints.

The administrator creates canteens and stalls, approves vendor accounts,
lifts cash bans and undoes mistaken no-shows.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.core.errors import ConflictError, NotFoundError
from app.db.session import get_db
from app.db.types import utcnow
from app.models.support import AuditLog
from app.models.user import User, VendorApplication
from app.schemas.admin import (
    CanteenCreate,
    CanteenUpdate,
    StallCreate,
    StallUpdate,
    VendorAccountCreate,
    VendorAccountUpdate,
)
from app.services import audit, canteens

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


@router.get("/canteens")
def list_canteens(db: Session = Depends(get_db)) -> list[dict]:
    """Every canteen, with its stalls -- for the catalogue screen."""
    return canteens.list_canteens(db)


@router.patch("/canteens/{canteen_id}")
def update_canteen(
    canteen_id: int,
    payload: CanteenUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Change a canteen."""
    canteen = canteens.update_canteen(db, canteen_id, payload.model_dump(exclude_unset=True))
    audit.record(
        db,
        admin.id,
        "canteen.updated",
        target_type="canteen",
        target_id=canteen.id,
        detail={"name_en": canteen.name_en},
    )
    return {
        "id": canteen.id,
        "name_en": canteen.name_en,
        "name_zh": canteen.name_zh,
        "is_active": canteen.is_active,
    }


@router.post("/stalls", status_code=201)
def create_stall(
    payload: StallCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Add a stall to a canteen."""
    stall = canteens.create_stall(db, payload.model_dump())
    audit.record(
        db,
        admin.id,
        "stall.created",
        target_type="stall",
        target_id=stall.id,
        detail={"name_en": stall.name_en, "canteen_id": stall.canteen_id},
    )
    return {
        "id": stall.id,
        "canteen_id": stall.canteen_id,
        "name_en": stall.name_en,
        "name_zh": stall.name_zh,
        "is_active": stall.is_active,
    }


@router.patch("/stalls/{stall_id}")
def update_stall(
    stall_id: int,
    payload: StallUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Change a stall -- including hiding it from the customers."""
    stall = canteens.update_stall(db, stall_id, payload.model_dump(exclude_unset=True))
    audit.record(
        db,
        admin.id,
        "stall.updated",
        target_type="stall",
        target_id=stall.id,
        detail={"name_en": stall.name_en, "hidden": stall.hidden},
    )
    return {
        "id": stall.id,
        "canteen_id": stall.canteen_id,
        "name_en": stall.name_en,
        "name_zh": stall.name_zh,
        "is_active": stall.is_active,
        "hidden": stall.hidden,
        "pause_orders": stall.pause_orders,
    }


@router.get("/stalls/{stall_id}/menu")
def stall_menu(
    stall_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> list[dict]:
    """The menu of a stall -- the administrator may look at a hidden one."""
    from app.services import catalog

    return catalog.get_menu(db, stall_id, include_hidden=True)


@router.delete("/stalls/{stall_id}", status_code=204)
def delete_stall(
    stall_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Response:
    """Remove a stall for good.

    A stall that has already served orders cannot be removed -- hide it
    instead.
    """
    canteens.delete_stall(db, stall_id)
    audit.record(
        db,
        admin.id,
        "stall.deleted",
        target_type="stall",
        target_id=stall_id,
    )
    return Response(status_code=204)


# --- The vendor accounts --------------------------------------------------


@router.get("/vendor-accounts")
def list_vendor_accounts(db: Session = Depends(get_db)) -> list[dict]:
    """Every address that may sign in as a vendor."""
    return canteens.list_vendor_accounts(db)


@router.post("/vendor-accounts", status_code=201)
def create_vendor_account(
    payload: VendorAccountCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Let an address sign in as a vendor, for one stall."""
    application = canteens.create_vendor_account(db, payload.email, payload.stall_id)
    audit.record(
        db,
        admin.id,
        "vendor_account.created",
        target_type="vendor_account",
        target_id=application.id,
        detail={"email": application.email, "stall_id": application.stall_id},
    )
    return {
        "id": application.id,
        "email": application.email,
        "stall_id": application.stall_id,
    }


@router.patch("/vendor-accounts/{application_id}")
def update_vendor_account(
    application_id: int,
    payload: VendorAccountUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Move a vendor to another stall."""
    application = canteens.update_vendor_account(db, application_id, payload.stall_id)
    audit.record(
        db,
        admin.id,
        "vendor_account.updated",
        target_type="vendor_account",
        target_id=application.id,
        detail={"email": application.email, "stall_id": application.stall_id},
    )
    return {
        "id": application.id,
        "email": application.email,
        "stall_id": application.stall_id,
    }


@router.delete("/vendor-accounts/{application_id}", status_code=204)
def delete_vendor_account(
    application_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Response:
    """Take an address off the vendor list."""
    canteens.delete_vendor_account(db, application_id)
    audit.record(
        db,
        admin.id,
        "vendor_account.deleted",
        target_type="vendor_account",
        target_id=application_id,
    )
    return Response(status_code=204)


@router.get("/no-shows")
def list_no_shows(db: Session = Depends(get_db), limit: int = 50) -> list[dict]:
    """The no-shows that have been recorded."""
    from app.models.order import NoShowEvent
    from app.models.user import User

    events = db.scalars(
        select(NoShowEvent).order_by(NoShowEvent.created_at.desc()).limit(limit)
    ).all()

    result = []
    for event in events:
        customer = db.get(User, event.user_id)
        reporter = db.get(User, event.reported_by)
        result.append(
            {
                "id": event.id,
                "ticket_id": event.ticket_id,
                "user_id": event.user_id,
                "user_email": customer.email if customer else "",
                "user_name": customer.name if customer else "",
                "reported_by": reporter.email if reporter else "",
                "reason": event.reason,
                "is_active": event.is_active,
                "created_at": event.created_at.isoformat() if event.created_at else None,
                "reverted_by": event.reverted_by,
                "reverted_at": event.reverted_at.isoformat() if event.reverted_at else None,
            }
        )
    return result


@router.post("/no-shows/{event_id}/revert")
def revert_no_show(
    event_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Undo a mistaken no-show mark."""
    from app.models.order import NoShowEvent

    event = db.get(NoShowEvent, event_id)
    if event is None:
        raise NotFoundError("That no-show does not exist.")
    if not event.is_active:
        return {"id": event.id, "is_active": False, "user_id": event.user_id}

    event.is_active = False
    event.reverted_by = admin.id
    event.reverted_at = utcnow()

    customer = db.get(User, event.user_id)
    if customer is not None:
        # The count goes down with the mark.
        customer.no_show_count = max(customer.no_show_count - 1, 0)

    db.commit()

    audit.record(
        db,
        admin.id,
        "no_show.reverted",
        target_type="no_show",
        target_id=event.id,
        detail={"user_id": event.user_id},
    )
    return {"id": event.id, "is_active": False, "user_id": event.user_id}


@router.post("/users/{user_id}/lift-cash-ban")
def lift_cash_ban(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Put cash back for a customer who was banned."""
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("That account does not exist.")

    user.cash_banned = False
    db.commit()

    audit.record(
        db,
        admin.id,
        "cash_ban.lifted",
        target_type="user",
        target_id=user.id,
        detail={"email": user.email},
    )
    return {"id": user.id, "cash_banned": False}


@router.get("/audit-log")
def audit_log(db: Session = Depends(get_db), limit: int = 50) -> list[dict]:
    """The most recent administrative actions."""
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
