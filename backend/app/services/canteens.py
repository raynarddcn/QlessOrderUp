"""The administrator's side of the catalogue.

The **canteens are fixed**: NTHU has three of them and they do not change.
The administrator works with the stalls inside them -- adding them, hiding
one while it is being renovated, and removing one that is gone for good.

The **vendor accounts** are the addresses that may sign in as a vendor. Each
one belongs to a stall, so two vendors can work in different stalls.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models.catalog import Canteen, Stall, StallHour
from app.models.order import Ticket
from app.models.user import User, VendorApplication


# --- The catalogue --------------------------------------------------------


def list_canteens(db: Session) -> list[dict]:
    """Every canteen, with all of its stalls -- the hidden ones too."""
    canteens = db.scalars(select(Canteen).order_by(Canteen.sort_order, Canteen.id)).all()
    result = []
    for canteen in canteens:
        stalls = db.scalars(
            select(Stall).where(Stall.canteen_id == canteen.id).order_by(Stall.id)
        ).all()
        result.append(
            {
                "id": canteen.id,
                "name_en": canteen.name_en,
                "name_zh": canteen.name_zh,
                "desc_en": canteen.desc_en,
                "desc_zh": canteen.desc_zh,
                "image_url": canteen.image_url,
                "stalls": [
                    {
                        "id": stall.id,
                        "name_en": stall.name_en,
                        "name_zh": stall.name_zh,
                        "is_active": stall.is_active,
                        "hidden": stall.hidden,
                        "pause_orders": stall.pause_orders,
                        "menu_item_count": db.scalar(
                            select(Ticket.id).where(Ticket.stall_id == stall.id).limit(1)
                        )
                        is not None,
                    }
                    for stall in stalls
                ],
            }
        )
    return result


def create_stall(db: Session, payload: dict) -> Stall:
    """Add a stall to a canteen."""
    canteen = db.get(Canteen, payload["canteen_id"])
    if canteen is None:
        raise NotFoundError("That canteen does not exist.")

    stall = Stall(
        canteen_id=canteen.id,
        name_en=payload["name_en"],
        name_zh=payload["name_zh"],
        desc_en=payload.get("desc_en", ""),
        desc_zh=payload.get("desc_zh", ""),
        is_active=payload.get("is_active", True),
        hidden=payload.get("hidden", False),
        slot_interval_minutes=payload.get("slot_interval_minutes", 10),
        slot_capacity=payload.get("slot_capacity", 20),
        slot_horizon_days=payload.get("slot_horizon_days", 3),
    )
    db.add(stall)
    db.flush()

    for weekday in range(5):  # Monday to Friday
        db.add(
            StallHour(
                stall_id=stall.id,
                weekday=weekday,
                open_time="11:00",
                close_time="14:00",
            )
        )

    db.commit()
    db.refresh(stall)
    return stall


def update_stall(db: Session, stall_id: int, payload: dict) -> Stall:
    """Change a stall -- including hiding it from the customers."""
    stall = db.get(Stall, stall_id)
    if stall is None:
        raise NotFoundError("That stall does not exist.")

    for field in ("name_en", "name_zh", "desc_en", "desc_zh", "image_url"):
        if field in payload and payload[field] is not None:
            setattr(stall, field, payload[field])
    for field in ("is_active", "hidden", "pause_orders"):
        if field in payload and payload[field] is not None:
            setattr(stall, field, payload[field])

    db.commit()
    db.refresh(stall)
    return stall


def delete_stall(db: Session, stall_id: int) -> None:
    """Remove a stall for good.

    A stall that has already served orders cannot be removed -- its history
    would go with it. Hide it instead.
    """
    stall = db.get(Stall, stall_id)
    if stall is None:
        raise NotFoundError("That stall does not exist.")

    served = db.scalar(select(Ticket.id).where(Ticket.stall_id == stall_id).limit(1))
    if served is not None:
        raise ConflictError(
            "That stall has already served orders. Hide it instead of removing it.",
            details={"reason": "has_orders"},
        )

    db.delete(stall)
    db.commit()


# --- The vendor accounts --------------------------------------------------


def list_vendor_accounts(db: Session) -> list[dict]:
    """Every address that may sign in as a vendor."""
    applications = db.scalars(
        select(VendorApplication).order_by(VendorApplication.created_at.desc())
    ).all()

    result = []
    for application in applications:
        stall = db.get(Stall, application.stall_id) if application.stall_id else None
        account = db.scalar(select(User).where(User.email == application.email))
        result.append(
            {
                "id": application.id,
                "email": application.email,
                "stall_id": application.stall_id,
                "stall_name_en": stall.name_en if stall else None,
                "stall_name_zh": stall.name_zh if stall else None,
                "has_signed_in": account is not None,
                "created_at": application.created_at.isoformat() if application.created_at else None,
            }
        )
    return result


def create_vendor_account(db: Session, email: str, stall_id: int | None) -> VendorApplication:
    """Let an address sign in as a vendor, for one stall."""
    normalised = (email or "").strip().lower()
    if not normalised or "@" not in normalised:
        raise ConflictError("That is not an email address.")

    existing = db.scalar(select(VendorApplication).where(VendorApplication.email == normalised))
    if existing is not None:
        raise ConflictError("That address is already a vendor.")

    if stall_id is not None:
        stall = db.get(Stall, stall_id)
        if stall is None:
            raise NotFoundError("That stall does not exist.")

    application = VendorApplication(
        email=normalised, stall_id=stall_id, status="approved", note=""
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


def update_vendor_account(
    db: Session, application_id: int, stall_id: int | None
) -> VendorApplication:
    """Move a vendor to another stall."""
    application = db.get(VendorApplication, application_id)
    if application is None:
        raise NotFoundError("That vendor account does not exist.")

    if stall_id is not None:
        stall = db.get(Stall, stall_id)
        if stall is None:
            raise NotFoundError("That stall does not exist.")

    application.stall_id = stall_id

    # The vendor's own account follows the assignment, so they can get in
    # to the right stall straight away.
    account = db.scalar(select(User).where(User.email == application.email))
    if account is not None:
        from app.models.user import StallMember

        db.query(StallMember).filter(StallMember.user_id == account.id).delete()
        if stall_id is not None:
            db.add(StallMember(stall_id=stall_id, user_id=account.id, staff_role="owner"))

    db.commit()
    db.refresh(application)
    return application


def delete_vendor_account(db: Session, application_id: int) -> None:
    """Take an address off the vendor list."""
    application = db.get(VendorApplication, application_id)
    if application is None:
        raise NotFoundError("That vendor account does not exist.")

    account = db.scalar(select(User).where(User.email == application.email))
    if account is not None:
        from app.models.user import StallMember

        db.query(StallMember).filter(StallMember.user_id == account.id).delete()

    db.delete(application)
    db.commit()
