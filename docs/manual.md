# OrderUp — operating manual

How each kind of person actually uses the app, and what to do when
something goes wrong.

- [Getting in](#getting-in)
- [For customers](#for-customers)
- [For stall vendors](#for-stall-vendors)
- [For administrators](#for-administrators)
- [Running it](#running-it)
- [When something is wrong](#when-something-is-wrong)

---

# Getting in

| You are | How you get in |
| --- | --- |
| **A consumer** | Any verified `@gapp.nthu.edu.tw` address, with **Sign in with Google** on `/signin`. |
| **A vendor** | `/vendor/signin` — the vendor door. Your address has to be approved first (see below). It does **not** have to be an NTHU one. |
| **An administrator** | Your address has to be in `ADMIN_EMAILS` in `.env`, then either door works. |

The vendor door only opens for vendors and administrators. A student who
presses the vendor button is told they are not registered as a vendor,
instead of quietly getting a student session.

**To make somebody a vendor:** sign in as an administrator, open **Admin →
Vendor approvals**, add the address, and press **Approve**. Pick the stall
they run in the same step. The address is then allowed in through
`/vendor/signin`.

**To make somebody an administrator:** put the address in `ADMIN_EMAILS` in
`.env` and restart the server — the list is read when the server starts.
`mise run seed` creates the account for the first address in the list.

**Why there are two Google buttons:** an OAuth client created inside the NTHU
Workspace only accepts that Workspace's accounts, so Google turns a vendor
away at the consent screen before the app ever sees them. **Sign in as a
vendor** uses a second client, created in a personal Google Cloud project, and
accepts any Google account. Until you have made that second client, the
vendor button falls back to the ordinary one.

---

# For customers

## Signing in

Use **Sign in with Google** with your NTHU account. Your address decides
what you get:

| Your address | You get |
| --- | --- |
| `@gapp.nthu.edu.tw` (verified) | the customer app — browse and order |
| an address an administrator approved | the vendor app — manage your stall |
| an address in the administrator list | the administrator app |
| anything else | nothing — the app says the account is not allowed |

If Google says your account is not allowed and you are a student, ask the
administrator to check that your address ends in `@gapp.nthu.edu.tw` and
that Google verified it.

## Ordering

1. **Browse.** The home screen lists the canteens and their stalls. Each
   stall shows how long you have to wait: *Ready now*, *~15 min wait*, or
   *Fully booked*. A stall that is closed says so, and a stall that has
   paused orders says *Not taking orders*.
2. **Filter** if you need to: *Vegetarian*, *Halal*, the allergens to avoid
   (*Peanut*, *Dairy*, *Gluten*, *Soy*, *Shellfish*, *Egg*), or *Only
   available*. The dietary labels are **as reported by the vendor** — they
   are not verified by us.
3. **Tap a dish.** A sheet slides up from the bottom with the choices:
   - **Spice** — required, pick one,
   - **Size** — Regular, or Large for NT$10 more,
   - **Add-ons** — pick any (Fried Egg +NT$15, Extra Rice +NT$10, Extra
     Vegetables +NT$15),
   - **Leave out** — pick any (Cilantro, Scallion).
   Set the quantity and press **Add to cart**. The price updates as you go.
4. **The cart.** The bar at the bottom of the screen shows the total; tap it
   to open the cart. You can change the quantity or remove a line.
   **One stall per cart** — the food is collected at one counter, so if
   you add something from another stall the app refuses and says so near
   the bottom of the screen. Empty the cart first, or order from the other
   stall another time. An empty cart never stands in the way: if you have
   emptied it, you can order from anywhere.
5. **Checkout.** Pick a **pickup time** for the stall (only the times the
   stall is open, and full ones are greyed out). Check the total and
   choose how to pay.

## Paying

| | LINE Pay | Cash |
| --- | --- | --- |
| How | You are sent to LINE to approve the payment, then come back | Nothing to do now — you pay at the counter |
| When | The order is confirmed the moment LINE approves it | The order is confirmed at once, and the stall knows to expect cash |
| Limits | — | One unpaid cash order at a time, and at most NT$1,000 per order |

> **All paid orders are final.** There is no refund and no cancellation.

## Collecting your food

The receipt shows the **pickup number** in large type — that is what the
stall calls. Show the screen at the counter. The ticket's status updates by
itself while you wait: *Paid → Cooking → Ready for pickup → Picked up*.

When your food is ready the app sends a **notification** (you are asked for
permission once, after your first order).

If you are told the order is ready but you cannot collect it within half an
hour of the pickup time, the stall may mark it as a **no-show**. The first
one is a warning; the second one stops you paying with cash. LINE Pay keeps
working. If it was a mistake, ask an administrator to undo it.

## Ordering together (團購)

Sometimes a group of friends orders from the same stall and collects at
the same time. That is a **group order**.

**Starting one.** Open the stall, and start a group order from there. Pick
the **pickup time** everybody will collect at, and who is paying:

| | Everyone pays | My treat |
| --- | --- | --- |
| Who pays | Each member pays for their own dishes with LINE Pay | The host pays for everybody, once |
| What the app shows | Who has paid and who has not | What each member owes the host |
| Settling up | Nothing — each person paid for themselves | Between friends, afterwards |

The group closes **at least fifteen minutes before the pickup**, so
everybody has a fair chance to pay. When the deadline passes, the group
closes and anybody who has not paid is dropped from it.

**Joining one.** The host shares the link (it looks like
`/groups/XXXXXX`). Open it, tap **Join this group**, and the dishes you
add from then on go into the **group's** cart — your own basket is left
alone. The group page shows:

- the stall, the collection time and the deadline, with the time left on
  a countdown,
- **Group code** — six characters, so the host can read it out loud,
- who is in the group and who has paid,
- your own group order, with its total.

**Paying.** In *everyone pays* mode, each member taps **Pay my share** and
pays with LINE Pay as usual; the stall sees their dishes once the money
has changed hands. In *my treat* mode, the host taps **Pay for everybody**
and pays the whole lot in one go; the app then shows what each member
owes, and each of them can tick off **I have paid the host back** so the
host does not have to ask.

A group order can be paid with **LINE Pay** or in **cash** at the counter,
like any other order. The cash limit is the same: **NT$1,000** per
order.

**A note on LINE.** If you open the link inside LINE's own browser, it
cannot sign in with Google. The app shows an **Open in your browser**
link, which hands the page to your normal browser.

---

# For stall vendors

## Getting access

A vendor account is an email address an administrator has approved. Once
approved, sign in with that address and the vendor app opens. Ask an
administrator to assign you to a stall — until then you can see the app but
not your queue.

## The two screens

| Screen | What it is for |
| --- | --- |
| **My menu** (`/vendor`) | your dishes, your prices, your photos, your opening hours |
| **Order queue** (`/vendor/queue`) | the orders waiting for your stall |

## Your menu

- **Add a dish** — the name in both languages, the price (whole NT$), and
  which category it belongs to.
- **Options** — every dish can have option groups: *pick one* (spice, size)
  and *pick any* (add-ons, leave out). The server checks the rules: a
  single-choice group takes exactly one, a required group has to be
  answered.
- **Sold out** — the switch under a dish. It disappears from the customer's
  menu immediately and comes back when you switch it off.
- **Hidden** — takes the dish off the menu but keeps it, so you can bring it
  back later. Past receipts are not affected.
- **Photos** — a picture per dish and one for your stall. JPEG, PNG or WebP,
  up to 8 MB. The picture is made small and large once, on your machine, so
  your customers do not wait for a big file. **There is no fullscreen
  viewer** — a picture is shown as it is, cropped to fit.
- **Opening hours and pausing** — the hours decide which pickup times are
  offered. The pause switch stops new orders without hiding your stall.

## Working the queue

The queue shows the orders waiting for your stall, oldest first, each with
its pickup number, the dishes and their options, and the time it was
picked for.

1. **Start cooking** — the customer sees *Cooking*.
2. **Ready for pickup** — the customer gets a notification and their
   receipt changes.
3. **Picked up** — the order is finished.

Tickets only move **forwards**. There is no refund and no cancellation, so
a ticket that has been picked up stays picked up.

### Group orders in the queue

When a group orders from your stall, the queue looks the same — one
ticket per person in *everyone pays* mode, each with its own pickup
number.

In *my treat* mode the host pays for the whole group, so there is **one
ticket** with everybody's dishes on it. Each dish carries the name of the
member who ordered it, so you can still bag them by name.

## No-shows

If a customer does not collect a cash order, you may mark it as a **no-show**
**30 minutes after the pickup time**. The button stays greyed out until
then, and says why.

The first no-show warns the customer. The second stops them paying with
cash. If you mark one by mistake, ask an administrator to undo it — they
can, and it is logged.

## Things you cannot do

- Cancel an order or refund it. Paid orders are final.
- Change a price that an order has already been placed at — the receipt
  keeps the price from the moment of ordering.
- See an order before it is paid. A ticket only appears in your queue once
  the customer has paid (or has chosen cash).

---

# For administrators

## The three tabs

| Tab | What it is for |
| --- | --- |
| **Vendor approvals** | add an address to the vendor whitelist, approve or reject it |
| **Canteens & stalls** | create the canteens and their stalls, pause a stall |
| **No-shows** | the recorded no-shows, the customers, and the two overrides |

## Setting the catalogue up

1. **Canteens & stalls → Add a canteen** — the name in both languages.
2. **Add a stall** — pick the canteen, give it a name in both languages. A
   new stall gets Monday to Friday, 11:00–14:00, and the vendor can change
   it.
3. The vendor fills in their own dishes, prices and photos.

## Approving a vendor

1. **Vendor approvals → add the address** of the vendor.
2. **Approve** it, and assign the stall it belongs to.
3. The address now signs in as a vendor, attached to that stall.

Vendors do not have a school address, so this is why the whitelist exists.

## No-shows and cash bans

- **No-shows tab → Undo** takes back a mistaken mark, and the count goes
  down with it.
- **Customers tab → Put cash back** lifts a cash ban. The account was never
  closed — only the cash method was blocked.

Both actions go to the **audit log**.

## The demo login

While `DEV_LOGIN_ENABLED=true` in `.env`, the sign-in screen has a **demo
login** panel: any address, with a role you choose. It applies the same
rules as Google — an approved vendor address still becomes a vendor. Use it
for demos; **never** turn it on in production.

---

# Running it

Everything goes through [mise](https://mise.jdx.dev); the toolchain is
pinned in `mise.toml`.

```bash
mise install          # Python 3.12 and Node 22
mise run setup        # virtualenv, dependencies, .env
mise run seed:mock    # two mock canteens to try the flow with
mise run dev          # FastAPI :8000 and Vite :5173
```

For a demo on one machine (one URL, one process):

```bash
mise run build        # compile the SPA into backend/app/static
mise run dev-api      # FastAPI serves the API *and* the interface
```

## The checks to run before a demo

```bash
mise run check          # tests, type-check, the language ratio
mise run check-demo     # the whole customer journey against a running server
mise run check-oauth    # the Google credentials
mise run check-linepay  # the LINE Pay credentials (needs the channel set up)
```

## The commands that change the data

| Command | What it does |
| --- | --- |
| `mise run seed` | migrations and the administrator account; the catalogue stays empty |
| `mise run seed:demo` | the invented demo catalogue |
| `mise run seed:mock` | two mock canteens for testing the flow |
| `mise run seed:clear` | empties the catalogue, leaving the accounts |

> `seed:mock` and `seed:clear` **wipe the catalogue**. Do not run them once
> the real canteen data is in.

---

# When something is wrong

| Symptom | What it usually means |
| --- | --- |
| "Google sign-in is not configured" | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` are missing from `.env` |
| "LINE Pay is not configured" / the option is greyed out | the channel id or secret is missing from `.env` |
| LINE Pay says **1104 Merchant not found** | the sandbox does not know the channel: LINE Pay must be **enabled** for it, and the credentials must come from the **LINE Pay section → Developer tools → Manage Link Key** (the Messaging API tab has a different secret) |
| The customer is told the order expired | the ten-minute hold ran out while they were in LINE; nothing was charged, and the cart is still there |
| A vendor cannot see an order | the order has not been paid yet — a ticket appears in the queue after the payment is confirmed |
| The queue is empty but there are orders | the orders were placed at another stall |
| "You already have a cash order that has not been collected" | the one-unpaid-cash-order rule; the first order has to be collected first |
| The picture does not appear | check the file is under 8 MB and is a JPEG, PNG or WebP |
| The interface is in the wrong language | the language button in the header, top right |
| Nothing works after a pull | `mise run setup`, then `mise run migrate` |

## The two rules that cause the most confusion

1. **No refunds.** A paid order is final. There is no cancel button and no
   refund endpoint, on purpose.
2. **Prices come from the server.** The customer sends *what* they ordered,
   never *how much*. The backend re-reads every price from the database, so
   a tampered request cannot change a total.
