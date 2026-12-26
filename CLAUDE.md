# CLAUDE.md — working on OrderUp

**OrderUp** is the NTHU canteen preorder app (I2P final project): order
ahead from your phone, skip the queue, pick up when it is ready.

The GitHub repository is `QlessOrderUp`; the product is called **OrderUp**
everywhere a user sees it — the interface, the receipts, the order codes.
Keep the two apart: `QlessOrderUp` is the repository, `OrderUp` is the app.

This file is the map of the project. Read it before changing anything.

---

## 1. The hard constraints — not negotiable

1. **The repository must stay above 50% Python by byte count** (GitHub
   Linguist). Business logic belongs on the backend, not in the SPA. Run
   `mise run ratio` before every commit that adds frontend code; the script
   reproduces Linguist's calculation and fails below the threshold.
2. **No refunds.** A paid order is final. There is no vendor reject button,
   no refund endpoint and no cancellation of paid tickets.
3. **Prices are computed on the server.** The client may send item ids,
   quantities and option choices — never prices. The backend re-reads every
   price from the database.
4. **The LINE Pay channel secret never enters the repository.** It lives in
   `.env` (gitignored). `.env.example` documents every variable.
5. **Vendors only see a ticket after payment is confirmed** (`paid`), or for
   cash orders once the ticket exists as `cash_due`.
6. **The catalogue is empty by default.** `mise run seed` creates the
   administrator and nothing else. The real canteen data arrives later as a
   folder of CSV files and images; the invented catalogue lives behind
   `mise run seed:demo` and the small test one behind `mise run seed:mock`.
   Both are development fixtures, not part of the product.

## 2. The commands

Everything runs through [mise](https://mise.jdx.dev); the toolchain is pinned
in `mise.toml` (Python 3.12, Node 22).

| Command | What it does |
| --- | --- |
| `mise install` | Install the pinned Python and Node versions |
| `mise run setup` | Create `.venv`, install backend + frontend dependencies, seed `.env` |
| `mise run migrate` | Apply the database migrations |
| `mise run seed` | Apply migrations and create the administrator (the catalogue stays empty) |
| `mise run seed:demo` | Also insert the invented demo catalogue |
| `mise run seed:mock` | Put in the two mock canteens used to test the customer flow |
| `mise run seed:clear` | Remove every canteen, stall and dish |
| `mise run dev` | Run FastAPI (:8000) and the Vite dev server (:5173) |
| `mise run build` | Build the SPA into `backend/app/static` for single-port demoing |
| `mise run test` | Run the backend pytest suite |
| `mise run test:frontend` | Run the frontend unit tests (Node's built-in runner) |
| `mise run typecheck` | Type-check the Vue frontend (`vue-tsc`) |
| `mise run ratio` | Verify Python is still above 50% of the repository bytes |
| `mise run check` | test + test:frontend + typecheck + ratio |
| `mise run check-oauth` | Verify the Google OAuth credentials against Google |
| `mise run check-oauth-redirect` | Follow the sign-in redirect, check what Google answers |
| `mise run check-demo` | Smoke-test the catalogue, the vendor flow, the pictures and the ordering |
| `mise run check-linepay` | Verify the LINE Pay sandbox credentials against the live sandbox |
| `mise run check-ui` | The UI acceptance check: phone and tablet widths, with screenshots |

## 3. The repository map

```
backend/
  app/
    main.py            FastAPI app factory, the /media and SPA mounts, lifespan
    core/              config, errors, security, deps, SSE broker, i18n, JSON columns
    db/                engine, session, declarative base, the seed
    models/            SQLAlchemy models (one module per schema area)
    schemas/           Pydantic request/response models
    api/routers/       HTTP handlers, one module per feature area
    services/          Business logic -- the rules live here, not in routers
      auth.py            who gets which role
      catalog.py         reading the catalogue
      canteens.py        the administrator's side of the catalogue
      menu.py            the vendor's menu
      media.py           uploading and resizing the pictures
      cart.py            the shopping cart
      pricing.py         working out what an order costs
      hold.py            the ten-minute hold
      slot.py            the pickup time slots
      order.py           orders, tickets and the receipt
      payment.py         starting and confirming a payment
      linepay.py         the LINE Pay client
      order_code.py      the order code and the pickup number
      group.py           group orders (團購): the deadline and the split
      audit.py           the administrative trail
    locale/            en.json / zh_TW.json -- the interface vocabulary
    static/            the built SPA (generated, gitignored)
  media/               uploaded pictures (user data, gitignored)
  tests/               pytest suite
  alembic/             database migrations
frontend/
  src/
    api/client.ts      fetch wrapper: the cookie, the JSON and the error envelope
    api/media.ts       the image URL convention and the placeholder gradient
    api/types.ts       the shapes the API returns -- mirrors docs/api.md
    stores/            Pinia stores: session, catalog, realtime, i18n
    components/        DishImage, DietaryBadges, VendorDishRow, VendorDishEditor
    components/ui/     the shared kit: buttons, inputs, badges, dialogs, states
    views/             one file per screen
scripts/               setup.py, dev.py, check_language_ratio.py, check_*.py
docs/                  schema.md, api.md, linepay-sandbox.md, demo-runbook.md
```

## 4. How it is wired

```
Browser (a phone is about 393 x 873 CSS pixels)
   │  fetch /api/*             (session cookie)
   │  EventSource /api/events
   ▼
FastAPI — one process, one port
   ├── /             → the built SPA
   ├── /assets/*     → hashed SPA assets      (immutable)
   ├── /media/*      → uploaded pictures      (immutable, nosniff)
   └── /api/*        → routers → services → models → SQLite
```

The rules that keep it tidy:

- **Routers stay thin.** A router validates the input, calls a service and
  returns a response. Pricing, stock, hold expiry, slot capacity, picture
  handling and status transitions belong in `services/`.
- **Views never call `api` directly for shared data** — they go through a
  store, so the shape of the data lives in one place. Only the stores know
  the API shapes.
- **There is one EventSource.** `stores/realtime` owns it and fans the
  events out to listeners.
- **Every interface string comes from the catalogue**
  (`backend/app/locale/*.json`, fetched from `GET /api/i18n/{lang}`).
  `t()` is for interface text; `pick()` is for bilingual content from the
  database. The `i18n.isZh ? '…' : '…'` pattern does not appear in a
  component. **Everything follows the language**: a screen must not keep
  the old wording after the language changes.
- **Money is integer TWD** everywhere (`price_twd`, `total_twd`). LINE Pay
  requires integers; no decimals, ever.
- **Timestamps are naive UTC** in the database, converted once.
- **Bilingual content lives in `*_en` / `*_zh` columns.**
- **Soft delete, never hard delete.** `menu_items.is_hidden` keeps old
  receipts intact. Ordered lines snapshot their name and price.
- **Live updates go through the SSE broker** (`app/core/events.py`):
  `broker.publish(channel, event, data)`. Channels: `public`, `user:{id}`,
  `stall:{id}`, `canteen:{id}`, `admin`. Publishing is thread-safe (the
  routers run in a threadpool).
- **Errors use the app envelope**: raise `AppError` subclasses from
  `app/core/errors.py` (`NotFoundError`, `ValidationError`,
  `PermissionError_`, `AuthError`, `ConflictError`, `PaymentError`).
- **Starlette's `SessionMiddleware` must stay installed.** Authlib keeps the
  OAuth state and the PKCE verifier in the Starlette session; without the
  middleware the sign-in endpoint fails with an assertion error. There is a
  test guarding this.
- **The tests are hermetic**: `backend/tests/conftest.py` clears the Google
  credentials and points the app at a temporary database, so a developer's
  own `.env` can never change the result of the suite.

## 5. The consumer flow

The interface is **mobile-first**: most Android phones are 1080×2400
physical, which is 393×873 CSS pixels. One column on a phone, two on a
tablet, three on a desktop.

1. **Home (`/`)** — a pinned search box and filter chips (vegetarian,
   halal, allergens to avoid, only what is available), then the canteens and
   their stalls as photo cards. A live-order banner sits above everything
   when an order is running.
2. **Stall page (`/stalls/:id`)** — the stall photo, opening hours and the
   pause notice, then the menu by category with a pinned category bar.
   Tapping a dish opens a **bottom sheet** with the option groups, a
   quantity stepper and one big *Add to cart* button at the bottom.
3. **Cart** — a bottom sheet reached from a fixed bottom bar. **One stall
   per cart**: the food is collected at one counter, so adding from
   another stall is refused, and a message floats near the bottom saying
   so.
4. **Checkout (`/checkout`)** — where and when (the pickup time slot), what
   (one line per stall ticket, so the split is visible), and how (LINE Pay
   or cash), with the **ten-minute hold countdown** next to the total.
5. **Payment** — the tap leaves for LINE's own page; LINE comes back to the
   server, which **re-checks the hold before confirming**. An expired hold
   is never confirmed and nothing is charged.
6. **Receipt (`/orders/:code`)** — the **pickup number is the biggest thing
   on the screen**, one card per stall ticket with its own live status, and
   the order code smaller, for the kitchen.
7. **Order history (`/orders`)** — grouped by day, with the total spending
   at the top.

The mobile rules: safe areas (`env(safe-area-inset-*)`) on the header and
the bottom bar, tap targets of at least 44 px, primary actions at the
bottom where the thumb is, sheets rather than pages for anything that is a
sub-task, nothing hidden behind a hover, and the live connection shown as a
dot in the header.

## 6. Order identifiers

| | Order code | Pickup number |
| --- | --- | --- |
| Format | `OU-7K3M9Q4` | `FR-12` |
| Unique per | order, for ever | stall, per day |
| Stored in | `orders.code` | `tickets.pickup_number` |

- The **order code** is six random characters from an alphabet without
  `I`, `L`, `O` and `U`, plus a check character that catches a mistyped
  code. It is generated on the server, and the `UNIQUE` constraint is the
  guarantee. The integer primary key is **never shown**: it is sequential
  and therefore guessable.
- The **pickup number** counts up per stall, per day, and is shown with the
  stall's short code, because a bare number would be ambiguous at the wrong
  counter in a multi-stall order.
- Past orders keep the same code for ever, so a link to an old receipt
  never breaks.

Both are made by `app/services/order_code.py`.

## 7. The interface rules

The rules below come from `OrderUp_BUILD_SPEC.md` §3, which is the highest
priority in that file. `mise run check-ui` enforces the measurable ones.

- **One shell for every consumer page** — `components/layout/ConsumerShell.vue`.
  No page sets its own width.
- The **top bar** is 56 px and full width: the logo on Home, otherwise a
  back arrow and the title; **one** language button, showing the language
  you switch *to*. No sign-out here (it is on the Me page) and no
  unlabelled status dots.
- The **tab bar** — Home, Cart, Orders, Me — is fixed at the bottom on
  every consumer page except sign-in and payment.
- The **cart bar** ("View cart · 2 items · NT$180") sits above the tab bar,
  only on the canteen and stall pages, and only when the cart has items.
- The content is centred at **960 px** from 768 px and full width below
  that; the menu lists are in two columns from 768 px.
- **Nothing hides behind the fixed bars**, and the content is padded for
  them plus `env(safe-area-inset-bottom)`.
- `100dvh`, never `100vh`. Tap targets at least 44×44 px. **Body text at
  least 15 px, inputs 16 px** (which also stops iOS zooming on focus).
- **Grey text has to be readable** — `text-ink-400` is only 2.6:1 on white,
  so it is not used; `text-ink-500` (4.8:1) is the lightest grey.
- System fonts, including `PingFang TC` and `Microsoft JhengHei`.
- **The design tokens live in `frontend/src/style.css`** (Tailwind v4's
  `@theme`): the brand palette, the ink greys, the radii and the shadows.
  Everything else is built from the shared kit in `components/ui/`, so a
  change to the card or the button changes the whole app at once.
- **A dish with no photo shows a gradient**, drawn inline as SVG from one of
  six fixed pairs picked by `id % 6` — so a dish keeps its colour even if
  it is renamed. It costs **zero requests**, so there is nothing to wait
  for.
- **A picture is resized once, on the machine that uploads it**, into a
  320 px and a 960 px version. The browser gets the small one on a phone
  (`srcset` + `sizes`), and `loading="lazy"` means it only fetches the
  pictures near the viewport.
- **The picture sits in a box of a fixed ratio**, so the text around it
  never jumps while it loads.
- **There is no fullscreen viewer.** No lightbox, no zoom, no click to
  expand — a picture is a decorative element in a fixed box, and there is no
  component in the codebase that opens one.
- **Every state has a screen**: empty, loading (skeletons), error (with a
  retry), and the specific empty state for that screen — no canteens yet,
  no dishes yet, no search results, no stall assigned.
- **The vendor screen is tablet-first**: two panes from 768 px, the dish
  list on the left and the editor on the right.

## 8. The schema

The tables live in `backend/app/models/`, one module per area; the
migration is in `backend/alembic/versions/`. Change the model, then run
`alembic revision --autogenerate` from `backend/`.

`docs/schema.md` is the source of truth, table by table. Two conventions
apply everywhere: money is integer TWD, and timestamps are naive UTC.

Two schema questions are still open, and both are additive:

- a hand-set `short_code` on `stalls`, instead of deriving it from the
  name;
- a composite index on `orders (user_id, created_at)` for the order
  history.

## 9. The build order

Follow the milestone list; do not skip ahead, because the later milestones
depend on the schema being frozen.

| Milestone | Contents | Status |
| --- | --- | --- |
| M0 | Scaffold, mise environment, CI-style checks, GitHub | **done** |
| M1 | SQLAlchemy schema (30 tables), Alembic migration, Google OAuth, dev-login, role routing, admin vendor approval | **done** |
| M2 | Catalogue browsing, vendor menu management, option groups, sold-out toggles | **done** |
| M2.5 | Empty catalogue, vendor picture uploads, gradient placeholders, the interface refresh | **done** |
| M3 | Cart, the ten-minute hold, LINE Pay sandbox, receipts, order history | **done**, except the real sandbox payment |
| M4 | Vendor queue, cash mode, no-show rules, admin overrides | **done** |
| M5 | Multi-stall cart and per-stall tickets | **done** as part of M3 |
| M6 | Live wait times | **done** |
| M7 | Group orders (團購) | **done** |

**M3 has to pull in the minimum of the slot work** (generating the slots,
the capacity check and reserving one in the hold), because the hold has to
check that the selected slot has room. The wait-time display stays in M6.

### Where M7 left things

- **A group hangs off one pickup slot**, so it is collected at one counter
  at one time. The rules live in `app/services/group.py`; the router
  (`app/api/routers/groups.py`) only moves data in and out.
- **The deadline** is never later than fifteen minutes before the pickup.
  The sweeper that releases the expired holds also closes the groups
  (`expire_groups`): anybody who has not paid is dropped and their group
  cart is emptied.
- **A cart belongs to a group as well as to a person** (`carts.group_id`),
  so the food a member orders for the group stays apart from the food
  they order for themselves. Only the group's own stall may go into it.
- **Two ways to pay**: `individual` — each member pays for their own
  share with LINE Pay; `host_pays` — the host pays for the lot, once, and
  the app works out who owes what. **Cash is not offered** for a group
  order: it is paid at the counter, one person at a time.
- **A host-paid group ticket records whose dish is whose**
  (`ticket_items.added_by`), so the kitchen can still bag them by name.
- **The shared link carries `openExternalBrowser=1`**, because LINE's own
  browser cannot sign in with Google; the app shows an "Open in your
  browser" link there.

### Where M6 left things

- **The wait times** come from `services/slot.py::wait_summary`: the earliest
  pickup slot with room left, and how long that is. A **closed** stall
  reports no wait — "4053 minutes" on a card is nonsense — but it still
  says when it next opens.
- The customer side follows the wait times over the event stream: a change in
  a slot publishes `slot.updated`, and the stall cards refresh themselves.
- The timezone helper lives in `app/core/timezone.py` (Taiwan, UTC+8, no
  daylight saving). `services/catalog.py` and `services/slot.py` both use
  it, so neither has to import the other.

### The catalogue and the vendor accounts

- **The three canteens are fixed** — Xiao Chi Bu (小吃部), Shui Mu (水木) and
  Feng Yun (風雲樓). The administrator cannot add or remove them; they
  work with the stalls inside them.
- **A stall can be hidden** by an administrator (`stalls.hidden`) — for
  instance while it is being renovated. It disappears from the customers'
  list and its page answers 404, but the vendor keeps it, with a bar
  telling them it has been hidden.
- **A vendor account belongs to one stall**, so two vendors can work in
  different stalls. The administrator adds the address, moves it to
  another stall, or removes it.
- **A stall that has served orders cannot be deleted** — hide it instead.

### Where M4 left things

- **The ticket state machine** lives in `app/services/order.py`
  (`TICKET_FLOW`): `paid | cash_due → cooking → ready → picked_up`, and
  `no_show` for a cash order only. There are **no refunds**, so nothing
  moves backwards and a `picked_up` ticket is finished.
- **The cash rules** are in `app/services/payment.py`
  (`check_cash_allowed`): one unpaid cash order at a time, the spending
  cap, and the cash ban. They are checked **before** the order is created,
  so a refused cash order leaves nothing behind.
- **The no-show rule**: the vendor may mark a cash order 30 minutes after
  the pickup time. The first one warns, the second one stops the customer
  paying with cash — LINE Pay and the account keep working. The
  administrator can revert the mark and lift the ban; both go to the audit
  log.
- A ticket knows its pickup time (`tickets.pickup_slot_id`), which is what
  the timing rule is measured from and what the queue shows.

### Where M3 left things

- **The order of business matters and must not be reordered**: the order is
  created, the stock is **held** for ten minutes, the customer approves the
  payment, and only then is the hold checked again and the payment
  confirmed. An expired hold is never paid for — there are no refunds.
- The LINE Pay client is `services/linepay.py`. The sandbox serves
  `POST /v3/payments/request` (the classic `/v3/payments/requests` 404s),
  and every request carries `X-LINE-ChannelId`, `X-LINE-Authorization` (a
  Base64 HMAC-SHA256 over `secret + path + body + nonce`) and
  `X-LINE-Authorization-Nonce`. The answers arrive with HTTP 200 even when
  they refuse, so the `returnCode` is what decides.
- The pickup slots only exist inside the stall's opening hours.
- **The hold question is settled**: a hold now points at its order
  (`holds.order_id`), so the hold is found for the right order even when
  the same person has more than one on the go.

## 10. Where to look

- `docs/manual.md` — **the operating manual**: how customers order, how
  stall vendors work the queue, what the administrator does, and what to do
  when something goes wrong. Read this one to answer anyone's "how do I…".
- `docs/schema.md` — the table-by-table schema; the source of truth for the
  database.
- `docs/api.md` — the endpoint contract, kept in step as routers are added.
- `docs/linepay-sandbox.md` — the LINE Pay sandbox endpoints and fields, and
  the list of what still has to be verified against the live sandbox.
- `docs/demo-runbook.md` — how to run the demo, and how to demo it from a
  phone through a tunnel.
- `M7_STATUS.md` — what the group orders (團購) delivered, and what is
  still to be done.
