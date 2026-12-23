# M2 status — catalogue browsing and vendor menu management

**Milestone:** M2 · **Branch:** `feature/m2-catalog` · **Status:** complete

Scope delivered: catalogue browsing, vendor menu management, option groups
and sold-out toggles. M3 (cart, holds, LINE Pay, receipts) was **not**
started.

---

## What is implemented

### a) Catalogue browsing (public)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/catalog/canteens` | canteens with a summary of their stalls |
| `GET /api/catalog/stalls/{id}` | one stall with its opening hours |
| `GET /api/catalog/stalls/{id}/menu` | the menu by category, with filters |
| `GET /api/catalog/search?q=` | search every menu |
| `GET /api/catalog/filters` | the dietary flags and allergens understood |

- Filters: `dietary` (veg, halal), `exclude_allergens`, `available_only`,
  `search`.
- Hidden dishes never reach the public menu; a sold-out dish stays listed and
  is flagged `is_available: false`; a category with nothing left in it is
  left out rather than shown empty.
- Whether a stall is open is computed from its opening hours **in Taiwan
  time** (UTC+8, no daylight saving) and its pause switch.

### b) Vendor menu management (protected)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/vendor/stalls` | the stalls I may manage |
| `GET /api/vendor/menu?stall_id=` | my menu, **including hidden dishes** |
| `POST/PATCH /api/vendor/menu-items` | add a dish, change its details |
| `POST /api/vendor/menu-items/{id}/availability` | the sold-out switch |
| `POST /api/vendor/menu-items/{id}/visibility` | hide (soft delete) / restore |
| `POST/PATCH/DELETE /api/vendor/option-groups/...` | option groups |
| `POST/PATCH/DELETE /api/vendor/option-choices/...` | choices inside a group |
| `PATCH /api/vendor/stalls/{id}` | description, opening hours, pause orders |

- A vendor may only touch their own stalls; an administrator may touch any;
  a consumer gets 403.
- The server enforces the option rules: a `single` group allows exactly one
  choice, a required group needs at least one, and `max_selections` cannot be
  below `min_selections`.
- Every change publishes a `menu.updated` event on the stall, canteen and
  public channels, so the customer view follows along live.

### c) Interface

- **Customer:** canteen list with search, dietary/allergen filter chips and
  open/closed badges; a stall page with the menu, prices, dietary labels and
  sold-out styling.
- **Vendor:** a tablet-friendly management screen -- stall picker, pause
  switch, add-a-dish form, per-dish price editing, sold-out and hidden
  switches, and an option-group editor (add a group, add a choice with a
  price delta, delete either).
- Both are bilingual (EN / 中文) and the interface picks the language from the
  visitor's choice.

## Tests and checks

| Check | Result |
| --- | --- |
| `mise run test` | **62 passed** (56 + 6 new broker tests) |
| `mise run typecheck` | clean (`vue-tsc --noEmit`) |
| `mise run build` | 135 KB JS / 19 KB CSS |
| `mise run ratio` | **Python 76.6%** (threshold 50%) |
| `mise run check-demo` | every check passed against the running server |

`scripts/check_demo_flow.py` walks the whole M2 path against a live server:
browse anonymously → approve a vendor → sign in as that vendor → mark a dish
sold out → confirm the change arrives on the event stream → confirm the
public menu follows → hide the dish → confirm it leaves the public menu but
stays in the vendor's menu. It restores the data it changed.

## Schema

**No schema changes.** `docs/schema.md` already carried everything M2 needs,
and no extra migration was written.

## Bugs found and fixed along the way

- **The demo login did not attach a vendor to their stall.** Only the Google
  sign-in path did, so a demo vendor signed in with the vendor role but with
  an empty stall list and could not reach their own menu. Both paths now share
  the same membership logic, with a test guarding it.
- **The vendor endpoints accepted any signed-in user.** A consumer could read
  the vendor menu API. The router now requires the vendor or admin role.
- **Empty menu categories were returned** to customers when everything in them
  was sold out or hidden.

## Needs your input

1. **The vendor interface is functional but plain.** It has no confirmation
   dialogs and no undo. Worth a pass if the visual comparison against the
   other team matters.
2. **Photos.** `menu_items.image_url` and `stalls.image_url` exist but
   nothing uploads to them — the demo dishes have no pictures. Deciding
   whether to add image upload (needs a file store) or to use fixed URLs is
   your call.
3. **Dietary labels say "as reported by the vendor"** in the interface, per
   the spec. There is no verification of those claims.
4. **The menu editor does not let a vendor reorder dishes or categories.**
   The `sort_order` columns exist and are used by the seed data; the editor
   would need drag-and-drop or up/down buttons.

## Exact next steps (M3)

M3 is **cart, the 10-minute hold, LINE Pay, receipts and order history**.
Nothing of it is started; the schema it needs (`carts`, `cart_items`,
`holds`, `pickup_slots`, `orders`, `tickets`, `payments`) is already in
`docs/schema.md` and already migrated.

1. `POST /api/cart`, `PATCH /api/cart/items/{id}`, `DELETE /api/cart` — one
   cart per user, **one canteen per cart** (re-read the prices server-side).
2. Option-group validation on the cart: required groups, `min/max`
   selections, the price deltas.
3. `POST /api/orders` — recompute every total from the database, split the
   cart into one ticket per stall, create the 10-minute hold.
4. A background task that expires holds and releases the stock.
5. `services/linepay.py` — the `LinePayClient`, the request call, the
   redirect back, the confirm call **with the hold re-checked first**, and
   the webhook. Verify against the live sandbox first and write the findings
   into `docs/linepay-sandbox.md` (the two documented API generations are
   still unverified).
6. Receipts with the pickup number, order history and the spending total.

Before starting, `docs/linepay-sandbox.md` needs its "to be verified" list
filled in against the real sandbox, and the Google OAuth client should be
moved out of *Testing* mode if the demo needs accounts that are not on the
test-user list.
