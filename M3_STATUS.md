# M3 status — the cart, the hold, the payment page and the receipt

**Status:** complete except for one payment against the real sandbox ·
**Branch:** `main`

M3 is **cart, the ten-minute hold, LINE Pay sandbox, receipts and order
history**. The multi-stall split (M5) and the wait times (M6) are not
started.

---

## What is implemented

### The cart

- `GET/POST/PATCH/DELETE /api/cart` — one active cart per user, and it may
  only hold items from **one canteen**. Adding from another canteen is a
  409, and the interface asks whether to start a new one.
- The option groups are checked on the server: a required group has to be
  answered, a single-choice group takes exactly one, and a multiple-choice
  group has to stay between its minimum and its maximum.
- **Every price is recomputed from the database.** The client sends item
  ids, quantities and choice ids — there is no price field to send.

### The checkout

- `POST /api/orders` recomputes the totals, splits the cart into **one
  ticket per stall**, and creates the **ten-minute hold** that reserves the
  items and the pickup slots.
- `GET /api/catalog/stalls/{id}/slots` — the pickup times, with the room
  left in each. Only the stall's opening hours are offered.
- The hold is checked **again** before the payment is confirmed. An expired
  hold is never confirmed and nothing is charged — there are no refunds.
- A background task releases the expired holds every thirty seconds.

### The LINE Pay client

Verified against the live sandbox on 2026-12-25 (see
`docs/linepay-sandbox.md`):

| Finding | Detail |
| --- | --- |
| The endpoint | `POST /v3/payments/request` — the classic `/v3/payments/requests` **404s** on the sandbox host |
| The headers | `X-LINE-ChannelId`, `X-LINE-Authorization`, `X-LINE-Authorization-Nonce` |
| The signature | Base64 HMAC-SHA256 over `channel_secret + api_path + body + nonce`, keyed with the channel secret |
| The answers | HTTP 200 even when they refuse — the `returnCode` decides (`0000` is success) |

`POST /api/webhooks/linepay` settles an order for the case where the
customer closed the browser before approving; the signature over the raw
body is checked.

### The customer screens

- **The dish sheet** — tapping a dish opens a bottom sheet with the option
  groups, a quantity stepper, the running price and one big *Add to cart*
  button at the bottom.
- **The cart sheet** — reached from a fixed bottom bar, with the
  one-canteen rule and the totals.
- **`/checkout`** — the pickup time per stall, the split into one ticket per
  stall, LINE Pay or cash, the **ten-minute hold countdown** next to the
  total, and the pay button.
- **`/orders/{code}`** — the receipt, with the **pickup number as the
  biggest thing on the screen** (`FR-12`), one card per stall ticket with
  its own live status, and the order code smaller, for the kitchen.
- **`/orders`** — the history and the spending tracker.

### The administrator's catalogue

The gap that the empty catalogue exposed is closed: the administrator can
now **create canteens and stalls** (`POST /api/admin/canteens`,
`POST /api/admin/stalls`), which is how the catalogue is built by hand
until the real CSV folder arrives. A new stall gets the default opening
hours (Monday to Friday, 11:00–14:00).

## Tests and checks

| Check | Result |
| --- | --- |
| `mise run test` | **104 passed** |
| `mise run test:frontend` | 8 passed |
| `mise run typecheck` | clean |
| `mise run ratio` | **Python 69.7%** (threshold 50%) |
| `mise run check-demo` | every check passed against the running server |

`scripts/check_demo_flow.py` now also walks the ordering: it puts a dish in
the cart, checks the total, checks out with cash, and checks the order
code, the pickup number, the receipt, the history and the spending.

## Bugs found and fixed along the way

- **The pickup times were generated around the clock.** A stall that opens
  from 11:00 to 14:00 offered a pickup at three in the morning — 553 slots.
  Only the opening hours get slots now (36 for the same stall).
- **The slot times were timezone-aware while the database stores them
  naive**, so the "already exists" check never matched and the second
  request broke the unique constraint.
- **`seed:clear` tripped over the new tables** — it now empties everything
  children first.

## Needs your input

1. **The real sandbox payment has not been run.** The client, the
   signature and the endpoint are verified, but no payment has gone
   through with real credentials, because there are none yet. The moment
   the channel id and secret are in `.env`, `mise run check-linepay` will
   make one sandbox payment and print its URL — open that URL and the whole
   chain is proved.
2. **The webhook's signature is unverified.** The request signature signs
   `secret + path + body + nonce`; the webhook probably signs the body
   alone, but that is still a guess. The check list in
   `docs/linepay-sandbox.md` says so.
3. **An order has no `hold_id`**, so the hold is found by matching the
   newest active hold for the same user and canteen. It works, but a column
   would be cleaner — one small migration, worth adding with the next one.
4. **The vendor cannot see the order queue yet** (M4). The tickets are
   created and the events are published, but there is no screen that shows
   them.
5. **The interface still has no notifications** — the system notification
   for "ready for pickup" needs M4, when the ticket status changes.

## Exact next steps (M4)

1. **The vendor queue** — the vendor's tablet screen showing the tickets
   for their stall, with the status buttons: cooking → ready → picked up.
   The tickets are already created and the `ticket.status` events are
   already published, so this is mostly the screen.
2. **Cash mode** — the rules: at most one unpaid cash order per user, a
   spending cap, and cash disabled for a user with two no-shows.
3. **The no-show flow** — the vendor marks a cash order as a no-show 30
   minutes after the pickup time; the first one warns, the second disables
   cash; the administrator can lift the ban and revert a mistaken mark.
4. **The administrator's overrides** — lift a cash ban, revert a no-show,
   and see the audit log.
5. **The notification** — ask for the permission once, after the first
   order, and show a system notification when a ticket becomes ready.
