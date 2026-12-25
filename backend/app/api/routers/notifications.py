"""The notifications of the signed-in customer."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.services import notification as notification_service

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def my_notifications(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict]:
    """My notifications, newest first."""
    return notification_service.list_for(db, user.id)
