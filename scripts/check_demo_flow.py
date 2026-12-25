#!/usr/bin/env python
"""Smoke-test the catalogue and vendor menu flow against a running server.

It walks through the whole M2 path the way the demo does:

1. browse the canteens and a menu as an anonymous visitor,
2. approve a vendor address as an administrator,
3. sign in as that vendor and mark a dish as sold out,
4. check that the public menu shows it as sold out,
5. check that the live event stream carries the change,
6. hide the dish and check that it leaves the public menu but stays in the
   vendor's own menu.

Run it against a server that is already up::

    mise run dev        # in one terminal
    mise run check-demo # in another
"""

from __future__ import annotations

import io
import json
import secrets
import sys
import threading
import time
from pathlib import Path

import httpx
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402

BASE = get_settings().public_base_url.rstrip("/")
ADMIN_EMAIL = "raynarddcn@users.noreply.github.com"
VENDOR_EMAIL = "chef@gapp.nthu.edu.tw"

# A fresh customer for every run: there may only be one unpaid cash order at
# a time, so an order left over from an earlier run would block the next one.
CUSTOMER = f"student.demo.{secrets.token_hex(4)}@gapp.nthu.edu.tw"

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'ok' if ok else 'FAIL'}]   {label}{(' -- ' + detail) if detail else ''}")
    if not ok:
        failures.append(label)


def login(client: httpx.Client, email: str, role: str | None = None) -> None:
    body: dict[str, object] = {"email": email}
    if role:
        body["role"] = role
    response = client.post("/api/auth/dev/login", json=body)
    response.raise_for_status()


def main() -> int:
    print(f"Checking {BASE}\n")

    with httpx.Client(base_url=BASE, timeout=20.0) as client:
        # 1. Public browsing
        print("1. Browsing as a visitor")
        canteens = client.get("/api/catalog/canteens").json()
        if not canteens:
            print("  The catalogue is empty -- run `mise run seed:demo` first.")
            return 1
        check("canteens are listed", len(canteens) > 0, f"{len(canteens)} canteens")

        stall = canteens[0]["stalls"][0]
        menu = client.get(f"/api/catalog/stalls/{stall['id']}/menu").json()
        items = [item for category in menu for item in category["items"]]
        check("the menu has dishes", len(items) > 0, f"{len(items)} dishes")
        check(
            "the dishes carry their option groups",
            any(item["option_groups"] for item in items),
        )

        # 2. Administrator approves a vendor
        print("\n2. Approving a vendor")
        login(client, ADMIN_EMAIL, "admin")
        me = client.get("/api/auth/me").json()
        check("the administrator is recognised", me["role"] == "admin", me["email"])

        applications = client.get("/api/admin/vendor-applications").json()
        existing = next((a for a in applications if a["email"] == VENDOR_EMAIL), None)
        if existing is None:
            created = client.post(
                "/api/admin/vendor-applications",
                json={"email": VENDOR_EMAIL, "stall_id": stall["id"]},
            )
            check("the vendor application was created", created.status_code == 201)
            application_id = created.json()["id"]
        else:
            application_id = existing["id"]

        approved = client.patch(
            f"/api/admin/vendor-applications/{application_id}",
            json={"status": "approved", "stall_id": stall["id"]},
        )
        check("the vendor application was approved", approved.status_code == 200)

        # 3. The vendor signs in and manages the menu
        print("\n3. The vendor manages the menu")
        client.cookies.clear()
        login(client, VENDOR_EMAIL)
        me = client.get("/api/auth/me").json()
        check("the vendor is recognised", me["role"] == "vendor", me["email"])
        check("the vendor owns a stall", bool(me["stall_ids"]), str(me["stall_ids"]))

        vendor_menu = client.get(f"/api/vendor/menu?stall_id={stall['id']}").json()
        vendor_items = [item for category in vendor_menu for item in category["items"]]
        check("the vendor sees the whole menu", len(vendor_items) > 0)

        target = vendor_items[0]

        # 4. The live event stream
        print("\n4. The live event stream")
        events: list[dict] = []
        connected = threading.Event()
        listening = threading.Event()

        def listen() -> None:
            with httpx.Client(base_url=BASE, timeout=30.0) as stream_client:
                with stream_client.stream("GET", "/api/events") as response:
                    # Only publish once the subscription is actually open,
                    # otherwise the event is sent to nobody.
                    connected.set()
                    for line in response.iter_lines():
                        if line.startswith("event:"):
                            events.append({"event": line.split(":", 1)[1].strip()})
                            listening.set()
                        if len(events) >= 1:
                            break

        listener = threading.Thread(target=listen, daemon=True)
        listener.start()
        if not connected.wait(timeout=15):
            check("the event stream could be opened", False)
            return 1
        check("the event stream is open", True)

        # 5. Sold out
        print("\n5. Marking a dish as sold out")
        response = client.post(
            f"/api/vendor/menu-items/{target['id']}/availability",
            json={"is_available": False},
        )
        check("the sold-out switch worked", response.status_code == 200)

        listening.wait(timeout=10)
        check(
            "the change was pushed over the event stream",
            any(event["event"] == "menu.updated" for event in events),
            ", ".join(event["event"] for event in events) or "no events",
        )

        public_menu = client.get(f"/api/catalog/stalls/{stall['id']}/menu").json()
        public_items = {item["id"]: item for category in public_menu for item in category["items"]}
        check(
            "the public menu shows the dish as sold out",
            public_items.get(target["id"], {}).get("is_available") is False,
        )

        # 6. Hiding
        print("\n6. Hiding a dish")
        response = client.post(
            f"/api/vendor/menu-items/{target['id']}/visibility",
            json={"is_hidden": True},
        )
        check("the dish was hidden", response.status_code == 200)

        public_menu = client.get(f"/api/catalog/stalls/{stall['id']}/menu").json()
        public_items = {item["id"]: item for category in public_menu for item in category["items"]}
        check("the hidden dish left the public menu", target["id"] not in public_items)

        vendor_menu = client.get(f"/api/vendor/menu?stall_id={stall['id']}").json()
        vendor_items = {item["id"]: item for category in vendor_menu for item in category["items"]}
        check(
            "the vendor still sees the hidden dish",
            vendor_items.get(target["id"], {}).get("is_hidden") is True,
        )

        # Put it back so the demo starts from a clean state.
        client.post(
            f"/api/vendor/menu-items/{target['id']}/visibility", json={"is_hidden": False}
        )
        client.post(
            f"/api/vendor/menu-items/{target['id']}/availability", json={"is_available": True}
        )

        # 7. A picture
        print("\n7. Uploading a picture")
        buffer = io.BytesIO()
        Image.new("RGB", (1200, 900), "#3355ff").save(buffer, format="JPEG", quality=90)

        response = client.post(
            f"/api/vendor/menu-items/{target['id']}/image",
            files={"file": ("photo.jpg", buffer.getvalue(), "image/jpeg")},
        )
        check("the picture was uploaded", response.status_code == 200, response.text[:120])
        if response.status_code == 200:
            base = response.json()["image_url"]
            check("the picture has two sizes", len(response.json()["sizes"]) == 2)

            served = client.get(f"{base}-960.jpg")
            check("the picture is served", served.status_code == 200, f"{len(served.content)} bytes")
            check(
                "the picture is cached for a year",
                "max-age=31536000" in served.headers.get("cache-control", ""),
                served.headers.get("cache-control", ""),
            )
            check(
                "the picture is served as nosniff",
                served.headers.get("x-content-type-options") == "nosniff",
            )

            public_menu = client.get(f"/api/catalog/stalls/{target['stall_id']}/menu").json()
            public_items = {
                item["id"]: item for category in public_menu for item in category["items"]
            }
            check(
                "the public menu points at the picture",
                public_items.get(target["id"], {}).get("image_url") == base,
            )

            client.delete(f"/api/vendor/menu-items/{target['id']}/image")
            check("the picture was removed", client.get(f"{base}-960.jpg").status_code == 404)

        # 8. Ordering
        print("\n8. Ordering")

        # The rule is one unpaid cash order at a time, so a cash order left
        # over from an earlier run has to be collected first. The vendor
        # does that here -- which is what happens in real life.
        client.cookies.clear()
        login(client, "chef@gapp.nthu.edu.tw", "vendor")
        for ticket in client.get("/api/vendor/queue").json():
            if ticket["status"] in ("cash_due", "paid"):
                for status in ("cooking", "ready", "picked_up"):
                    client.patch(
                        f"/api/vendor/tickets/{ticket['id']}/status", json={"status": status}
                    )

        client.cookies.clear()
        login(client, CUSTOMER)

        menu = client.get(f"/api/catalog/stalls/{stall['id']}/menu").json()
        item = next(
            entry
            for category in menu
            for entry in category["items"]
            if entry["is_available"]
        )

        # Answer the required option groups.
        choice_ids = [
            choice["id"]
            for group in item["option_groups"]
            if group["is_required"]
            for choice in group["choices"]
            if choice["is_available"]
        ][:1]

        response = client.post(
            "/api/cart/items",
            json={"menu_item_id": item["id"], "quantity": 2, "choice_ids": choice_ids},
        )
        check("the dish went into the cart", response.status_code == 201, response.text[:120])
        cart = response.json()
        check("the cart total is right", cart["total_twd"] == item["price_twd"] * 2, str(cart["total_twd"]))

        slots = client.get(f"/api/catalog/stalls/{stall['id']}/slots").json()
        check("the pickup times are offered", len(slots) > 0, f"{len(slots)} slots")

        response = client.post(
            "/api/orders",
            json={
                "payment_method": "cash",
                "slot_ids": {str(item["stall_id"]): slots[0]["id"]},
            },
        )
        check("the checkout worked", response.status_code == 201, response.text[:160])
        if response.status_code == 201:
            order = response.json()
            check("the order has a code", order["code"].startswith("OU-"), order["code"])
            check(
                "the ticket has a pickup number",
                order["tickets"][0]["pickup_number"] is not None,
                str(order["tickets"][0].get("pickup_label")),
            )
            check("the order is cash due", order["payment_status"] == "cash_due")

            receipt = client.get(f"/api/orders/{order['code']}")
            check("the receipt is reachable", receipt.status_code == 200)
            check(
                "the history shows the order",
                any(entry["code"] == order["code"] for entry in client.get("/api/orders").json()),
            )
            check(
                "the spending counts the order",
                client.get("/api/orders/spending").json()["total_twd"] == order["total_twd"],
            )

            # 9. The vendor works the queue
            print("\n9. The vendor queue")
            client.cookies.clear()
            login(client, "chef@gapp.nthu.edu.tw", "vendor")

            queue = client.get("/api/vendor/queue").json()
            check("the order is in the queue", len(queue) >= 1, f"{len(queue)} tickets")
            if queue:
                ticket = queue[-1]
                check(
                    "the ticket has a pickup number",
                    ticket["pickup_number"] is not None,
                    str(ticket.get("pickup_label")),
                )
                check("the ticket knows its pickup time", bool(ticket["pickup_at"]))
                check(
                    "the ticket lists the dishes",
                    bool(ticket["items"]) and ticket["items"][0]["name_en"] == item["name_en"],
                )

                for status in ("cooking", "ready"):
                    response = client.patch(
                        f"/api/vendor/tickets/{ticket['id']}/status", json={"status": status}
                    )
                    check(f"the ticket became {status}", response.status_code == 200, response.text[:120])

                # The customer sees it.
                client.cookies.clear()
                login(client, CUSTOMER)
                receipt = client.get(f"/api/orders/{order['code']}").json()
                check(
                    "the customer sees it is ready",
                    receipt["tickets"][0]["status"] == "ready",
                    receipt["tickets"][0]["status"],
                )
                check(
                    "the customer got a notification",
                    len(client.get("/api/notifications").json()) >= 1,
                )

    print()
    if failures:
        print(f"{len(failures)} check(s) failed: {', '.join(failures)}")
        return 1
    print("Every check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
