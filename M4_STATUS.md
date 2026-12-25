# M4 status — the vendor queue, the cash rules and the no-show

**Status:** complete · **Branch:** `main`

M4 is **the vendor's order queue, the cash rules, the no-show handling and
the administrator's overrides**. M5 was in effect done already (the checkout
splits one order into one ticket per stall), so it is marked as such.

---

## What is implemented

### The vendor queue

`GET /api/vendor/queue` — the orders waiting for the stall, oldest first,
each with:

- the **pickup number big** (`FR-12`), the way the vendor calls it,
- the customer's name (and how many no-shows they have),
- the dish lines with their options,
- **the pickup time** it was booked for,
- whether the order may be marked as a no-show yet.

The screen is `/vendor/queue`, tablet-first: the tickets are grouped into
*waiting*, *cooking* and *ready*, and it follows the live events, so the
queue moves by itself.

### The ticket state machine

```
LINE Pay : paid     -> cooking -> ready -> picked_up
Cash     : cash_due -> cooking -> ready -> picked_up
                                 \-> no_show   (cash only)
```

- **No refunds means no backwards moves**: a `ready` ticket cannot go back
  to `cooking`, and a `picked_up` ticket is finished. An illegal move is a
  409 with the allowed moves in the answer.
- Moving a ticket to `ready` creates the customer's **notification** and
  publishes the change, so their receipt follows along by itself.

### The cash rules

Checked on the server, in `services/payment.py`, **before** the order is
created — so a refused cash order leaves nothing behind:

- **one unpaid cash order at a time** (an order that has been collected
  does not count any more),
- **a spending cap** (`CASH_SPENDING_CAP_TWD`, NT$500 by default),
- **a customer with a cash ban cannot pay cash** — LINE Pay still works and
  the account is never closed.

### The no-show rules

- The vendor may mark a cash order as a no-show **30 minutes after the
  pickup time**; before that it is refused, and the button says why.
- The **first** no-show is a warning; the **second** stops the customer
  paying with cash.
- The administrator can **revert** a mark (the count goes down with it) and
  **lift** a ban. Both go to the audit log.

### One schema change

`tickets.pickup_slot_id` — the pickup time a ticket was booked for. It is
what the timing rule is measured from and what the queue shows. One
additive migration, with the existing rows backfilled from their holds.
`orders.pickup_deadline_at` (which existed but was never written) is now
filled in with the last of the pickup times.

## Tests and checks

| Check | Result |
| --- | --- |
| `mise run test` | **119 passed** (15 new) |
| `mise run test:frontend` | 8 passed |
| `mise run typecheck` | clean |
| `mise run ratio` | **Python 69.0%** (threshold 50%) |
| `mise run check-demo` | every check passed against the running server |

`scripts/check_demo_flow.py` now also walks the queue: the customer orders,
the ticket appears in the vendor's queue with its pickup number and pickup
time, the vendor moves it to cooking and then to ready, and the customer's
receipt follows along — with a notification waiting for them.

## Bugs found and fixed along the way

- **A collected cash order still blocked the next one.** The check looked
  at the payment status, which stays `cash_due` for ever. It now looks at
  the ticket: an order that has been picked up (or given up on) does not
  count.
- **The cash rules ran after the order was created**, so a customer over
  the limit got an order they could not pay for. They now run first.
- The migration Alembic generated had an **unnamed foreign key**, which
  SQLite refuses; it was written by hand with the backfill.

## Needs your input

1. **The LINE Pay credentials are still refused by the sandbox**
   (`1104 Merchant not found`). The channel id `20134…` is not a merchant
   the sandbox knows. The three things to check, in order: that **LINE Pay
   is enabled** for the channel, that the credentials come from the **LINE
   Pay section → Developer tools → Manage Link Key** (the Messaging API tab
   has a different secret), and that the channel has actually joined LINE
   Pay. `mise run check-linepay` prints the same three steps.
2. **The webhook signature is still a guess.** It needs a real payment to
   observe.
3. **The queue does not sort by pickup time**, only by creation. With one
   stall the two are nearly the same, but with several orders waiting it
   would matter.
4. **The vendor cannot cancel an order**, by design (no refunds), and there
   is no "the customer is on the way" note — the vendor cannot tell a
   customer who has not left yet from one who has.
5. **The notification is a browser notification.** It needs the customer's
   permission and only works while the tab is open in a browser; a real
   phone push would need a service worker and a push server.

## Exact next steps

**M6 — live wait times** (small): the earliest free slot per stall on the
customer side, so students can avoid a long queue. The slots and their
capacity are already there; only the display is missing.

**M7 — group orders (團購)** (the headline differentiator): a host creates
a group with a pickup time and a deadline and shares a link; everyone
joins and pays their own share, or the host pays for everybody and the app
works out who owes what.

Before M7, the two open schema questions are worth settling in one small
migration: a reliable link between an order and its hold, and a hand-set
`stalls.short_code`.
