# M2.5 status — empty catalogue, pictures, interface refresh

**Status:** complete · **Branch:** `main` (committed in three steps)

This milestone did three things together, because they pull in the same
direction: reset the catalogue, build the picture pipeline, and rebuild the
interface around a shared design layer.

M3 (cart, holds, LINE Pay, receipts) was **not** started.

---

## What is implemented

### The catalogue is empty by default

- `mise run seed` applies the migrations and creates the administrator
  account — nothing else.
- The invented catalogue (3 canteens, 7 stalls, 21 dishes) moved behind
  `mise run seed:demo`. It is a development fixture, not part of the
  product.
- `mise run seed:clear` empties the catalogue again, leaving the accounts
  alone.

The real canteen data arrives later as a folder of CSV files and images;
until then the app shows an honest empty state.

### Pictures, uploaded by the vendors

- `POST`/`DELETE` `/api/vendor/menu-items/{id}/image` and the same for a
  stall.
- The server checks the content type and the size, decodes the file with
  Pillow, and writes two sizes of a **fresh** JPEG — 320 px and 960 px.
  Re-encoding drops the EXIF block and anything else hidden in the
  original, and the filename is always a fresh UUID, never the name the
  browser sent.
- The files live in `backend/media/` (not committed) and are served at
  `/media/` with a one-year cache lifetime and `nosniff`.
- `image_url` holds the base path; the concrete file is the base plus a
  size suffix. The convention lives in `backend/app/services/media.py` and
  `frontend/src/api/media.ts`, and is written down in `docs/api.md`.
- A dish with **no** photo shows a gradient drawn inline as SVG from a hash
  of its name: **zero requests**, so there is nothing to wait for.
- A dish with a photo gets `loading="lazy"`, `decoding="async"`,
  `srcset`/`sizes` and a fixed-ratio box, so the phone downloads the small
  version, the browser only fetches the pictures near the viewport, and the
  text around them never jumps while they load.
- **There is no fullscreen viewer** — no lightbox, no zoom, no click to
  expand. There is no component in the codebase that opens one.

### The interface refresh

- **A design layer**: the palette, the radii and the shadows are Tailwind
  v4 `@theme` tokens in `frontend/src/style.css`, and the repeated pieces
  are a shared kit in `frontend/src/components/ui/` (button, badge, input,
  select, toggle, dialog, empty state, skeleton, page header, status pill).
- **Every screen rebuilt** on that kit: the canteen list, the stall page,
  the sign-in screen, the vendor screen, the admin screen, the status
  screen.
- **The vendor screen is tablet-first**: two panes from 768 px — the dish
  list with quick sold-out and hidden switches on the left, the editor with
  the picture, the details and the option groups on the right.
- **Every state has a screen**: empty, loading (skeletons), error (with a
  retry), and a specific empty state per screen — no canteens yet, no
  dishes yet, no search results, no stall assigned, no vendor applications.
- **Every interface string comes from the catalogue**
  (`backend/app/locale/*.json`), loaded before the app is mounted so
  nothing flashes. The `i18n.isZh ? '…' : '…'` pattern is gone from the
  components.
- **The routes are code-split**, so a customer never downloads the vendor
  or the admin code.
- **Mobile-first**, for a phone of about 393×873 CSS pixels: safe areas,
  44 px tap targets, sheets rather than pages for sub-tasks, and the
  picture rules above.

### Order identifiers

`backend/app/services/order_code.py` makes the **order code**
(`OU-7K3M9Q4` — six random characters from an alphabet without `I`, `L`,
`O` and `U`, plus a check character that catches a mistyped code) and the
**pickup number** (`FR-12`, per stall per day). The integer primary key is
never shown: it is sequential and therefore guessable.

## Tests and checks

| Check | Result |
| --- | --- |
| `mise run test` | **84 passed** |
| `mise run test:frontend` | **8 passed** (Node's built-in runner, no new dependency) |
| `mise run typecheck` | clean |
| `mise run ratio` | **Python 69.9%** (threshold 50%) |
| `mise run check-demo` | every check passed against the running server |

`scripts/check_demo_flow.py` now also walks the picture pipeline: it
uploads a picture, checks that it is served with the right cache headers,
that the public menu points at it, and that removing it takes the file away.

The frontend unit tests use Node's built-in test runner
(`node --test "src/**/*.test.ts"`) rather than Vitest, so the repository
gains no new dependency.

## Bugs found and fixed along the way

- **The vendor API did not return the stall's picture**, so the vendor
  screen could not show it.
- **The picture was written with a name derived from the upload**, which
  two uploads of `photo.jpg` would have collided on. It is a UUID now.

## Needs your input

1. **The vendor interface is functional but plain.** No drag-to-reorder for
   dishes or categories (the `sort_order` columns exist and the seed data
   uses them), and no bulk actions.
2. **The stall short code is derived from the English name** (`Fresh Rice
   Bowls` → `FR`). If the team would rather set it by hand, that is a
   column on `stalls` and therefore a migration.
3. **The order history query** sorts on `created_at` with only `user_id`
   indexed. A composite index `(user_id, created_at)` would serve it
   without a sort — one small migration, worth adding with the one M3
   needs anyway.
4. **The picture pipeline has no moderation.** Whatever a vendor uploads is
   what the customers see; there is no review step.
5. **Dietary labels say "as reported by the vendor"**, per the spec.
   Nothing verifies those claims.

## Exact next steps (M3)

M3 is **cart, the ten-minute hold, LINE Pay, receipts and order history**.
The schema it needs is already in `docs/schema.md` and already migrated;
nothing of M3 is started.

1. `POST /api/cart`, `PATCH /api/cart/items/{id}`, `DELETE /api/cart` — one
   cart per user, **one canteen per cart**, with the prices re-read on the
   server.
2. Option-group validation on the cart: required groups, `min`/`max`
   selections and the price deltas.
3. `POST /api/orders` — recompute every total from the database, split the
   cart into one ticket per stall, and create the ten-minute hold.
4. **Pull in the minimum of the slot work**: generating the slots, the
   capacity check and reserving a slot in the hold. The wait-time display
   stays in M6.
5. A background task that expires the holds and releases the stock.
6. `services/linepay.py` — the `LinePayClient`, the request call, the
   redirect back, the confirm call **with the hold re-checked first**, and
   the webhook. Verify against the live sandbox first and write the
   findings into `docs/linepay-sandbox.md`; the two documented API
   generations are still unverified.
7. The receipt with the pickup number, the order history and the spending
   total.

Before starting, the Google OAuth client should be moved out of *Testing*
mode if the demo needs accounts that are not on the test-user list.
