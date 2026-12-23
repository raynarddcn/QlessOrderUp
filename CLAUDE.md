# CLAUDE.md — working on OrderUp

**OrderUp** is the NTHU canteen preorder app (I2P final project).
The GitHub repository is `QlessOrderUp`; the product is called **OrderUp**
everywhere a user can see it (UI, receipts, order codes).

This file is the map of the project. Read it before changing anything.

---

## Hard constraints — these are not negotiable

1. **The repository must stay above 50% Python by byte count** (GitHub Linguist).
   Business logic belongs on the backend, not in the SPA. Run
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

## Commands

Everything runs through [mise](https://mise.jdx.dev); the toolchain is pinned
in `mise.toml` (Python 3.12, Node 22).

| Command | What it does |
| --- | --- |
| `mise install` | Install the pinned Python and Node versions |
| `mise run setup` | Create `.venv`, install backend + frontend dependencies, seed `.env` |
| `mise run migrate` | Apply the database migrations |
| `mise run seed` | Apply migrations and insert the starter catalogue |
| `mise run dev` | Run FastAPI (:8000) and the Vite dev server (:5173) |
| `mise run build` | Build the SPA into `backend/app/static` for single-port demoing |
| `mise run test` | Run the backend pytest suite |
| `mise run typecheck` | Type-check the Vue frontend (`vue-tsc`) |
| `mise run ratio` | Verify Python is still above 50% of the repository bytes |
| `mise run check` | test + typecheck + ratio |
| `mise run check-oauth` | Verify the Google OAuth credentials against Google |
| `mise run check-oauth-redirect` | Follow the sign-in redirect, check what Google answers |
| `mise run check-demo` | Smoke-test the catalogue and vendor flow against a running server |

## Layout

```
backend/
  app/
    main.py            FastAPI app factory, SPA mount, lifespan
    core/              config, errors, SSE event broker, i18n catalogue
    db/                engine, session, declarative base
    models/            SQLAlchemy models (one module per schema area)
    schemas/           Pydantic request/response models
    api/routers/       HTTP handlers, one module per feature area
    services/          Business logic -- the rules live here, not in routers
    locale/            en.json / zh_TW.json UI strings
    static/            built SPA (generated, gitignored)
  tests/               pytest suite
  alembic/             database migrations
frontend/
  src/
    api/client.ts      fetch wrapper, single place for session + error handling
    stores/            Pinia stores: session, cart, realtime, i18n
    views/             screens, grouped consumer/ vendor/ admin/
    components/        small presentational components
scripts/               setup.py, dev.py, check_language_ratio.py
docs/                  schema.md, api.md, linepay-sandbox.md, demo-runbook.md
```

## Conventions

- **Routers stay thin.** A router validates input, calls a service, returns a
  response. Pricing, stock, hold expiry, slot capacity and status
  transitions belong in `services/`.
- **Money is integer TWD** everywhere (`price_twd`, `total_twd`). LINE Pay
  requires integers; no decimals, ever.
- **Timestamps are UTC ISO-8601.**
- **Bilingual content lives in `*_en` / `*_zh` columns.** UI strings live in
  `backend/app/locale/*.json` and are fetched from `GET /api/i18n/{lang}` --
  there is no `vue-i18n` dependency, deliberately, to keep JS bytes low.
- **Soft delete, never hard delete.** `menu_items.is_hidden` keeps old
  receipts intact. Ordered lines snapshot their name and price.
- **Live updates go through the SSE broker** (`app/core/events.py`):
  `broker.publish(channel, event, data)`. Channels: `public`, `user:{id}`,
  `stall:{id}`, `admin`. Publishing is thread-safe (requests run in a
  threadpool).
- **Errors use the app envelope**: raise `AppError` subclasses from
  `app/core/errors.py` (`NotFoundError`, `ValidationError`,
  `PermissionError_`, `AuthError`, `ConflictError`, `PaymentError`).
- **Starlette's `SessionMiddleware` must stay installed.** Authlib keeps the
  OAuth state and PKCE verifier in the Starlette session; without the
  middleware the sign-in endpoint fails with an assertion error. There is a
  test guarding this.
- **The tests are hermetic**: `backend/tests/conftest.py` clears the Google
  credentials and points the app at a temporary database, so a developer's
  own `.env` can never change the result of the suite.

## Build order

Follow the milestone list in the project plan; do not skip ahead, because
later milestones depend on the schema being frozen.

| Milestone | Contents | Status |
| --- | --- | --- |
| M0 | Scaffold, mise environment, CI-style checks, GitHub | **done** |
| M1 | SQLAlchemy schema (30 tables), Alembic migration, seed data, Google OAuth, dev-login, role routing, admin vendor approval | **done** |
| M2 | Catalog browsing, vendor menu management, option groups, sold-out toggles | **done** |
| M3 | Cart, 10-minute hold, LINE Pay sandbox, receipts, order history | next |
| M4 | Vendor queue, cash mode, no-show rules, admin overrides | |
| M5 | Multi-stall cart and per-stall tickets | |
| M6 | Pickup time slots and live wait times | |
| M7 | Group orders (團購), EN/CN across the whole UI | |

### Where M2 left things

- Reading the catalogue lives in `app/services/catalog.py`; the vendor side is
  `app/services/menu.py`. Routers stay thin.
- `menu_items.is_available` is the sold-out switch and `is_hidden` is the soft
  delete. Only the vendor's own menu shows hidden dishes.
- Every menu change publishes a `menu.updated` event on the stall, canteen and
  public channels; the SPA listens for it and refreshes.
- Opening hours are compared in Taiwan time (UTC+8, no daylight saving).
- `scripts/check_demo_flow.py` (`mise run check-demo`) walks the whole flow
  against a running server, including the live event.

### Where M1 left things

- The schema lives in `backend/app/models/` (one module per area) and the
  migration in `backend/alembic/versions/`. Change the model, then run
  `alembic revision --autogenerate` from `backend/`.
- Role rules are in `backend/app/services/auth.py` — `resolve_role()` decides
  vendor / admin / consumer / rejected from the email address and the vendor
  whitelist. It is used by both the Google flow and the demo login.
- The seeded catalogue (3 canteens, 7 stalls, 21 dishes with option groups)
  comes from `backend/app/db/seed.py`; it is safe to run repeatedly.
- `DEV_LOGIN_ENABLED=true` (local `.env` only) exposes
  `POST /api/auth/dev/login`, which is how the demo works while Google
  OAuth is still unverified.

## Where to look

- `docs/schema.md` — the exact table-by-table schema (the source of truth for M1).
- `docs/api.md` — endpoint contract, kept in sync as routers are added.
- `docs/linepay-sandbox.md` — verified LINE Pay sandbox endpoints and fields.
- `docs/demo-runbook.md` — how to run the demo from a phone through a tunnel.
