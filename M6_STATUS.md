# M6 status — live wait times

**Status:** complete · **Branch:** `main`

M6 is **the live wait times**: how long a customer has to wait for a stall,
so they can pick between two of them instead of joining a queue they cannot
see. The slots and their capacity were already there from M3 — only the
display was missing.

---

## What is implemented

### The wait time

Every stall now reports, in the catalogue and on the stall page:

| Field | Meaning |
| --- | --- |
| `wait_minutes` | how long until the stall can hand over the next order |
| `next_slot_at` | the earliest pickup time with room left |
| `is_busy` | true when the wait is more than ten minutes |
| `message` | `soon`, `later`, `full` (no room left) or `closed` |

The stall card in the canteen list shows it as a small pill — *Ready now*,
*~15 min wait*, *Fully booked*, *Closed* — so a student can compare two
stalls at a glance.

### Live, not a snapshot

A change in a slot publishes a `slot.updated` event, and the customer side
refreshes the stall cards and the stall page. The events go out when a hold
is created (the slot is reserved), when it is committed (the slot is really
taken) and when it expires (the room comes back).

### A closed stall says so

The first version quoted the minutes until the next open slot, which meant
**"4053 min wait"** on a card for a stall that opens on Monday. A closed
stall now reports **no wait** — but still says when it next opens, which is
the useful part.

## Tests and checks

| Check | Result |
| --- | --- |
| `mise run test` | **122 passed** (3 new) |
| `mise run test:frontend` | 8 passed |
| `mise run typecheck` | clean |
| `mise run ratio` | **Python 68.9%** (threshold 50%) |
| `mise run check-demo` | every check passed against the running server |

## Bugs found and fixed along the way

- **A committed hold never consumed the slot's capacity.** The hold stopped
  being "active", so the reserved count fell — and the slot looked free
  again. The slot's `taken_count` now goes up when the hold is committed.
- **The wait time was quoted for closed stalls** — "4053 minutes". A closed
  stall reports no wait now.
- The timezone helper moved to `app/core/timezone.py`, because the
  catalogue and the slot service had started importing each other.

## The operating manual

`docs/manual.md` — how each kind of person uses the app:

- **For customers** — signing in and which account gets what, browsing and
  filtering, the option groups, the checkout, paying with LINE Pay or cash,
  collecting the food, and what to do when an order expires or is marked as
  a no-show.
- **For stall vendors** — getting access, the two screens, the menu, the
  photos, the opening hours, working the queue, when a no-show may be
  marked, and what a vendor cannot do.
- **For administrators** — the three tabs, setting the catalogue up,
  approving vendors, the no-show overrides, the demo login, and the commands.
- **Running it** — the commands, the ones that change the data, and the
  checks to run before a demo.
- **When something is wrong** — a table of symptoms and what they mean, and
  the two rules that cause the most confusion (no refunds, prices come from
  the server).

## Needs your input

1. **The wait time is one number per stall.** It does not account for how
   long the queue in front of the stall actually is, only for the pickup
   slots. A stall that is "ready now" but has six orders waiting still says
   "Ready now".
2. **The wait time counts from the slot, not from now.** If a stall has
   room in the 11:00 slot but it is 12:30, the wait is negative and shows
   as zero.
3. **The demo login creates a new customer every run**, so the demo
   database slowly fills up with `student.demo.*` accounts.
4. **The manual has not been translated** into Chinese — the interface is
   bilingual, the manual is English only.

## Exact next steps

**M7 — group orders (團購)**, the headline differentiator:

- a host creates a group with a canteen, a pickup time and a **deadline**,
  and shares a join link;
- **Individual pay** (the default): everyone joins, adds their own dishes and
  pays their own share; anyone who has not paid by the deadline is excluded;
- **My Treat**: the host pays for everybody, and the app works out who owes
  what;
- each paid share is stored as a normal order, linked by a shared group id.

Before that, the two open schema questions are worth settling in one small
migration: a reliable link between an order and its hold, and a hand-set
`stalls.short_code`.
