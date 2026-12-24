"""The LINE Pay client.

Verified against the live sandbox on 2026-12-25 (see
``docs/linepay-sandbox.md``):

* the endpoint is ``POST /v3/payments/request`` -- the classic
  ``/v3/payments/requests`` (plural) **404s** on the sandbox host;
* every request carries three headers:

  ==========================  ====================================================
  ``X-LINE-ChannelId``        the channel id
  ``X-LINE-Authorization``    a Base64 HMAC-SHA256 signature
  ``X-LINE-Authorization-Nonce``  a fresh nonce for every request
  ==========================  ====================================================

* the signature is computed over

  ``channel_secret + api_path + body_string + nonce``

  with the **channel secret as the HMAC key**, and Base64 encoded.
* the answers come back with HTTP 200 even when they are failures, so the
  ``returnCode`` in the body has to be checked: ``0000`` means success.

The client never raises for a business failure on its own -- the caller
decides what a failed payment means.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import PaymentError

#: The API path the payment request is posted to.
REQUEST_PATH = "/v3/payments/request"

#: The API path the payment confirmation is posted to.
CONFIRM_PATH_TEMPLATE = "/v3/payments/{transaction_id}/confirm"

#: The body of a successful answer.
SUCCESS_CODE = "0000"

#: How long to wait for LINE Pay.
TIMEOUT_SECONDS = 20.0


def make_nonce() -> str:
    """A fresh nonce for one request.

    The docs accept a UUID or a timestamp; a timestamp with a random
    suffix is enough and is easier to read in a log.
    """
    return f"{int(time.time() * 1000)}-{secrets.token_hex(8)}"


def sign(channel_secret: str, api_path: str, payload: str, nonce: str) -> str:
    """The value of the ``X-LINE-Authorization`` header.

    ``channel_secret + api_path + payload + nonce`` is signed with
    HMAC-SHA256, keyed with the channel secret, and Base64 encoded.
    """
    message = f"{channel_secret}{api_path}{payload}{nonce}"
    digest = hmac.new(
        channel_secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_webhook_signature(channel_secret: str, body: bytes, signature: str) -> bool:
    """Whether a webhook really came from LINE Pay.

    The webhook signs the raw body, not a concatenation.
    """
    if not signature:
        return False
    expected = base64.b64encode(
        hmac.new(channel_secret.encode("utf-8"), body, hashlib.sha256).digest()
    ).decode("ascii")
    return hmac.compare_digest(expected, signature)


class LinePayClient:
    """A thin client over the LINE Pay sandbox."""

    def __init__(
        self,
        channel_id: str | None = None,
        channel_secret: str | None = None,
        api_base: str | None = None,
    ) -> None:
        settings = get_settings()
        self.channel_id = channel_id or settings.line_pay_channel_id
        self.channel_secret = channel_secret or settings.line_pay_channel_secret
        self.api_base = (api_base or settings.line_pay_api_base).rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.channel_id and self.channel_secret)

    # --- The plumbing -----------------------------------------------------

    def _headers(self, method: str, api_path: str, payload: str, nonce: str) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-LINE-ChannelId": self.channel_id,
            "X-LINE-Authorization": sign(self.channel_secret, api_path, payload, nonce),
            "X-LINE-Authorization-Nonce": nonce,
        }

    def _post(self, api_path: str, body: dict[str, Any]) -> dict[str, Any]:
        """Post to the API and return the parsed answer."""
        if not self.configured:
            raise PaymentError("LINE Pay is not configured.")

        payload = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
        nonce = make_nonce()
        headers = self._headers("POST", api_path, payload, nonce)

        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
                response = client.post(
                    f"{self.api_base}{api_path}", content=payload, headers=headers
                )
        except httpx.HTTPError as error:
            raise PaymentError(f"Could not reach LINE Pay: {error}") from error

        try:
            answer = response.json()
        except ValueError:
            raise PaymentError(
                f"LINE Pay answered with something that is not JSON (HTTP {response.status_code})."
            ) from None

        return answer

    @staticmethod
    def _check(answer: dict[str, Any]) -> dict[str, Any]:
        """Turn a business failure into an error."""
        code = str(answer.get("returnCode", ""))
        if code == SUCCESS_CODE:
            return answer
        message = answer.get("returnMessage") or "LINE Pay refused the request."
        raise PaymentError(f"LINE Pay refused the request ({code}): {message}")

    # --- The calls --------------------------------------------------------

    def request_payment(
        self,
        *,
        order_id: str,
        amount: int,
        packages: list[dict[str, Any]],
        confirm_url: str,
        cancel_url: str,
        metadata: str | None = None,
    ) -> dict[str, Any]:
        """Ask LINE Pay for a payment.

        One entry in ``packages`` per stall ticket, so the LINE receipt
        mirrors the split the customer sees.
        """
        body: dict[str, Any] = {
            "orderId": order_id,
            "amount": amount,
            "currency": "TWD",
            "packages": packages,
            "redirectUrls": {"confirmUrl": confirm_url, "cancelUrl": cancel_url},
        }
        if metadata:
            body["metadata"] = metadata

        answer = self._check(self._post(REQUEST_PATH, body))
        return answer.get("info", {})

    def confirm_payment(self, transaction_id: str, amount: int) -> dict[str, Any]:
        """Confirm a payment after the customer approved it."""
        body = {"amount": amount, "currency": "TWD"}
        api_path = CONFIRM_PATH_TEMPLATE.format(transaction_id=transaction_id)
        answer = self._check(self._post(api_path, body))
        return answer.get("info", {})

    def query_payment(self, order_id: str) -> dict[str, Any]:
        """Look up a payment by our order id (the fallback for a missed webhook)."""
        api_path = "/v3/payments/requests"
        query = f"?orderId={order_id}"
        payload = ""
        nonce = make_nonce()
        headers = self._headers("GET", api_path + query, payload, nonce)
        headers.pop("Content-Type", None)

        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
                response = client.get(
                    f"{self.api_base}{api_path}{query}", headers=headers
                )
        except httpx.HTTPError as error:
            raise PaymentError(f"Could not reach LINE Pay: {error}") from error

        try:
            return response.json()
        except ValueError:
            raise PaymentError("LINE Pay answered with something that is not JSON.") from None
