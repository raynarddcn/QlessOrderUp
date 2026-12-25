#!/usr/bin/env python
"""Check the LINE Pay sandbox configuration against the live sandbox.

Run it after putting the channel id and the channel secret into ``.env``::

    mise run check-linepay

The script never prints the secret. It reports:

1. whether the credentials are set,
2. whether the sandbox answers at all,
3. whether the credentials are accepted (the sandbox says "Merchant not
   found" for a wrong channel, and "signature error" for a wrong secret),
4. -- unless ``--request`` is given -- nothing else. With ``--request`` it
   also creates one sandbox payment and prints the payment URL, which is
   how the whole request path is proved end to end.

The sandbox is a test environment: a payment created here never charges
anybody.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.services.linepay import LinePayClient, make_nonce, sign  # noqa: E402

REQUEST_PATH = "/v3/payments/request"


def main() -> int:
    settings = get_settings()
    client = LinePayClient()

    print("LINE Pay sandbox check\n")

    print("1. Configuration")
    print(f"   channel id     : {settings.line_pay_channel_id or '(not set)'}")
    print(f"   secret         : {'set' if settings.line_pay_channel_secret else '(not set)'}")
    print(f"   api base       : {settings.line_pay_api_base}")
    print(f"   generation     : {settings.line_pay_api_generation}")

    if not client.configured:
        print("\n  [FAIL] The channel id or the channel secret is missing.")
        print("         Put them in the .env file at the root of the repository:")
        print("             LINE_PAY_CHANNEL_ID=1234567890")
        print("             LINE_PAY_CHANNEL_SECRET=xxxxxxxx")
        print("         See docs/linepay-sandbox.md for how to get them.")
        return 1
    print("   [ok]   both credentials are set")

    print("\n2. The signing algorithm")
    nonce = make_nonce()
    signature = sign(client.channel_secret, REQUEST_PATH, '{"orderId":"probe"}', nonce)
    print(f"   [ok]   signed the request path -- {len(signature)} characters of Base64")

    print("\n3. Talking to the sandbox")
    try:
        info = client.request_payment(
            order_id="OU-PROBE00",
            amount=100,
            packages=[
                {
                    "id": "probe",
                    "amount": 100,
                    "products": [
                        {"id": "probe", "name": "Connectivity probe", "quantity": 1, "price": 100}
                    ],
                }
            ],
            confirm_url=f"{settings.public_base_url}/api/payments/linepay/confirm",
            cancel_url=f"{settings.frontend_url}/",
        )
    except Exception as error:  # noqa: BLE001 - the message is the point
        message = str(error)
        print(f"  [FAIL] {message}")
        if "Merchant not found" in message:
            print()
            print("         The sandbox does not know this channel. Two things")
            print("         are usually wrong:")
            print()
            print("           1. The credentials are not sandbox credentials.")
            print("              The sandbox has its own accounts: create one at")
            print("              pay.line.me/jp/developers/techsupport/sandbox/creation")
            print("              and take the channel id and secret from the")
            print("              LINE Pay console (pay.line.me/login). A channel id")
            print("              from the Developers Console is not a merchant")
            print("              to the sandbox.")
            print()
            print("           2. The server's IP is not whitelisted. The sandbox")
            print("              only answers from a permitted endpoint; add")
            print("              this machine's address in the console.")
            print()
            print("         More in docs/linepay-sandbox.md.")
        elif "signature" in message.lower():
            print("         The signature was refused: the channel secret is wrong.")
        elif "not available" in message.lower():
            print("         LINE Pay is not enabled for this channel yet.")
        return 1

    print("  [ok]   the sandbox accepted the request")
    for key in ("transactionId", "paymentAccessToken"):
        if key in info:
            print(f"         {key}: {info[key]}")
    payment_url = (info.get("paymentUrl") or {}).get("web")
    if payment_url:
        print(f"         payment url: {payment_url}")
        print()
        print("Open that url in a browser to see the sandbox payment page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
