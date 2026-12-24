"""The LINE Pay hop: the way back from LINE, and the webhook.

The customer leaves the app for LINE's payment page and comes back to
``/api/payments/linepay/confirm``. The browser is then sent on to the
receipt in the single-page app.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import PaymentError
from app.db.session import get_db
from app.models.order import Order
from app.services import payment as payment_service

router = APIRouter(prefix="/api", tags=["payments"])


def _frontend(path: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}{path}"


@router.get("/payments/linepay/confirm")
def confirm(
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """LINE Pay sends the customer back here.

    The order is confirmed, and the browser is sent on to the receipt.
    """
    order_id = request.query_params.get("orderId", "")
    settings = get_settings()

    from sqlalchemy import select

    order = db.scalar(select(Order).where(Order.code == order_id.upper().strip()))
    if order is None:
        return RedirectResponse(url=_frontend("/?error=unknown_order"), status_code=302)

    try:
        payment_service.confirm_payment(db, order)
    except PaymentError:
        return RedirectResponse(url=_frontend(f"/orders/{order.code}?error=payment_failed"), status_code=302)
    except Exception:  # noqa: BLE001 - the customer gets the receipt either way
        return RedirectResponse(url=_frontend(f"/orders/{order.code}?error=payment_failed"), status_code=302)

    return RedirectResponse(url=_frontend(f"/orders/{order.code}"), status_code=302)


@router.post("/webhooks/linepay")
async def webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    """LINE Pay tells us that a payment was made.

    This covers the case where the customer closed the browser before
    approving the payment.
    """
    body = await request.body()
    signature = request.headers.get("X-Line-Signature", "") or request.headers.get(
        "X-LINE-Signature", ""
    )
    return payment_service.handle_webhook(db, body, signature)
