"""Paying for an order.

The order of business is deliberate:

1. the order is created and the stock is **held** for ten minutes,
2. the customer is sent to LINE Pay to approve the payment,
3. when the customer comes back, the hold is **checked again** -- if it has
   expired the payment is not confirmed, because there is no refund,
4. the payment is confirmed with LINE Pay and the order becomes final.

The webhook covers the case where the customer closes the browser before
approving.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, PaymentError, PermissionError_
from app.core.events import EVENT_NOTIFICATION, broker
from app.db.types import utcnow
from app.models.order import Order, Payment, Ticket
from app.models.support import Notification
from app.models.user import User
from app.services import hold as hold_service
from app.services import order as order_service
from app.services.linepay import LinePayClient


def check_cash_allowed(db: Session, user: User, total_twd: int) -> None:
    """The rules for paying with cash.

    Three of them, all checked on the server:

    * a customer with a cash ban may not pay with cash -- but may still use
      LINE Pay, and the account is never closed,
    * only **one** unpaid cash order at a time,
    * a cash order may not be more than the spending cap.
    """
    settings = get_settings()

    if user.cash_banned:
        raise PermissionError_(
            "You cannot pay with cash at the moment. LINE Pay still works.",
            details={"reason": "cash_banned"},
        )

    # An order that has been collected (or given up on) does not count any
    # more -- only a cash order still waiting for the food does.
    unpaid = db.scalar(
        select(Order)
        .join(Order.tickets)
        .where(
            Order.user_id == user.id,
            Order.payment_method == "cash",
            Order.payment_status == "cash_due",
            Ticket.status.in_(["paid", "cash_due", "cooking", "ready"]),
        )
    )
    if unpaid is not None:
        raise ConflictError(
            "You already have a cash order that has not been collected.",
            details={"reason": "unpaid_cash_order", "order_code": unpaid.code},
        )

    if total_twd > settings.cash_spending_cap_twd:
        raise ConflictError(
            f"The cash limit is NT${settings.cash_spending_cap_twd}.",
            details={"reason": "cash_limit", "limit": settings.cash_spending_cap_twd},
        )


def _packages(order: Order) -> list[dict]:
    """One package per stall ticket, so the LINE receipt mirrors the split."""
    packages = []
    for ticket in order.tickets:
        products = []
        for item in ticket.items:
            products.append(
                {
                    "id": str(item.id),
                    "name": item.name_en,
                    "quantity": item.qty,
                    "price": item.unit_price_twd,
                }
            )
        packages.append(
            {
                "id": f"ticket-{ticket.id}",
                "amount": ticket.total_twd,
                "products": products,
            }
        )
    return packages


def start_payment(db: Session, order: Order) -> str:
    """Ask LINE Pay for a payment and return the URL the customer goes to."""
    client = LinePayClient()
    if not client.configured:
        raise PaymentError(
            "LINE Pay is not configured. Set LINE_PAY_CHANNEL_ID and LINE_PAY_CHANNEL_SECRET in .env."
        )

    settings = get_settings()
    confirm_url = f"{settings.public_base_url.rstrip('/')}/api/payments/linepay/confirm"
    cancel_url = f"{settings.frontend_url.rstrip('/')}/checkout?cancelled=1"

    info = client.request_payment(
        order_id=order.code,
        amount=order.total_twd,
        packages=_packages(order),
        confirm_url=confirm_url,
        cancel_url=cancel_url,
    )

    payment = db.scalar(select(Payment).where(Payment.order_id == order.id))
    if payment is None:
        payment = Payment(order_id=order.id, provider="linepay", amount_twd=order.total_twd)
        db.add(payment)
    payment.provider_txn_id = info.get("transactionId")
    payment.status = "pending"
    payment.request_payload = json.dumps(info, ensure_ascii=False)
    db.commit()

    return (info.get("paymentUrl") or {}).get("web", "")


def confirm_payment(db: Session, order: Order, transaction_id: str | None = None) -> Order:
    """Confirm the payment, but only if the hold is still alive."""
    hold = hold_service.active_hold_for_order(db, order)

    if hold is None or hold_service.is_expired(hold):
        hold_service.release_hold(db, hold) if hold else None
        _mark_expired(db, order)
        raise ConflictError(
            "The order was not paid in time and the food was released.",
            details={"order_code": order.code, "reason": "hold_expired"},
        )

    payment = db.scalar(select(Payment).where(Payment.order_id == order.id))
    txn_id = transaction_id or (payment.provider_txn_id if payment else None)
    if not txn_id:
        raise PaymentError("This order has no payment to confirm.")

    client = LinePayClient()
    info = client.confirm_payment(txn_id, order.total_twd)

    if payment is not None:
        payment.status = "confirmed"
        payment.provider_txn_id = txn_id
        payment.response_payload = json.dumps(info, ensure_ascii=False)
        payment.confirmed_at = utcnow()
        db.commit()

    order_service.confirm_order(db, order, paid=True)
    _notify(db, order)
    return order


def confirm_cash(db: Session, order: Order) -> Order:
    """A cash order: no provider, but the same shape."""
    order_service.confirm_order(db, order, paid=False)
    _notify(db, order)
    return order


def _mark_expired(db: Session, order: Order) -> None:
    """The payment did not happen in time."""
    order.payment_status = "expired"
    order.status = "cancelled"
    payment = db.scalar(select(Payment).where(Payment.order_id == order.id))
    if payment is not None:
        payment.status = "expired"
    db.commit()


def _notify(db: Session, order: Order) -> None:
    """Tell the customer, and tell the vendor's queue."""
    db.add(
        Notification(
            user_id=order.user_id,
            order_id=order.id,
            type="order.confirmed",
            title_en="Your order is confirmed",
            title_zh="訂單已確認",
            body_en=f"Order {order.code} is being prepared.",
            body_zh=f"訂單 {order.code} 正在製作中。",
        )
    )
    db.commit()
    broker.publish(
        f"user:{order.user_id}",
        EVENT_NOTIFICATION,
        {"order_code": order.code, "title_en": "Your order is confirmed"},
    )


def handle_webhook(db: Session, body: bytes, signature: str) -> dict:
    """Settle an order from the LINE Pay webhook."""
    client = LinePayClient()
    if not client.configured:
        raise NotFoundError("LINE Pay is not configured.")

    if not client.channel_secret:
        raise PaymentError("LINE Pay is not configured.")

    from app.services.linepay import verify_webhook_signature

    if not verify_webhook_signature(client.channel_secret, body, signature):
        raise PaymentError("The webhook signature did not match.")

    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PaymentError("The webhook body was not JSON.") from None

    order_id = payload.get("orderId")
    if not order_id:
        return {"status": "ignored", "reason": "no order id"}

    order = db.scalar(select(Order).where(Order.code == order_id))
    if order is None:
        return {"status": "ignored", "reason": "unknown order"}
    if order.payment_status in {"paid", "cash_due"}:
        return {"status": "already settled", "order_code": order.code}

    transaction_id = payload.get("transactionId")
    confirm_payment(db, order, transaction_id)
    return {"status": "settled", "order_code": order.code}
