"""In-app notifications.

A notification is a row in the ``notifications`` table plus a live event, so
the customer sees it straight away and finds it again in the app later.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.events import EVENT_NOTIFICATION, broker
from app.models.support import Notification


def notify(
    db: Session,
    user_id: int,
    *,
    type: str,
    title_en: str,
    title_zh: str,
    body_en: str = "",
    body_zh: str = "",
    order_id: int | None = None,
    ticket_id: int | None = None,
) -> Notification:
    """Write a notification and push it to the user's live stream."""
    notification = Notification(
        user_id=user_id,
        order_id=order_id,
        ticket_id=ticket_id,
        type=type,
        title_en=title_en,
        title_zh=title_zh,
        body_en=body_en,
        body_zh=body_zh,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)

    broker.publish(
        f"user:{user_id}",
        EVENT_NOTIFICATION,
        {
            "id": notification.id,
            "type": type,
            "title_en": title_en,
            "title_zh": title_zh,
            "body_en": body_en,
            "body_zh": body_zh,
            "order_id": order_id,
            "ticket_id": ticket_id,
        },
    )
    return notification


def list_for(db: Session, user_id: int, limit: int = 50) -> list[dict]:
    """The notifications of one user, newest first."""
    from sqlalchemy import select

    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": row.id,
            "type": row.type,
            "title_en": row.title_en,
            "title_zh": row.title_zh,
            "body_en": row.body_en,
            "body_zh": row.body_zh,
            "order_id": row.order_id,
            "ticket_id": row.ticket_id,
            "is_read": row.is_read,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
