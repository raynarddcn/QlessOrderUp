# HTTP API — OrderUp

Base URL in development: `http://localhost:8000/api`
In the single-port demo the SPA and the API share one origin.

All requests send the session cookie (`orderup_session`). Responses are JSON.

## Errors

Every error uses the same envelope:

```json
{ "error": { "code": "forbidden", "message": "...", "details": {} } }
```

| Code | HTTP | Meaning |
| --- | --- | --- |
| `unauthenticated` | 401 | No valid session |
| `forbidden` | 403 | Signed in, but not allowed |
| `not_found` | 404 | Unknown route or object |
| `validation_error` | 422 | The request did not make sense |
| `conflict` | 409 | The request collides with the current state |
| `payment_error` | 402 | The payment provider refused |
| `internal_error` | 500 | Unexpected failure |

---

## Meta

### `GET /api/health`
Liveness probe. Returns the environment and which integrations are configured.

### `GET /api/config`
The configuration the SPA is allowed to know: app name, supported languages,
whether the demo login is on, the cash spending cap.

### `GET /api/i18n/{lang}`
The UI strings for `en` or `zh_TW`.

## Authentication

### `GET /api/auth/google/login`
Redirects to Google. Requires `GOOGLE_CLIENT_ID` and
`GOOGLE_CLIENT_SECRET`; returns 401 with a clear message when they are
missing.

The authorised redirect URI is
`{PUBLIC_BASE_URL}/api/auth/google/callback`.

### `GET /api/auth/google/callback`
Finishes the OAuth flow, creates the session and redirects to the role's
landing page (`/` for consumers, `/vendor`, `/admin`).

### `GET /api/auth/me`
The signed-in user:

```json
{
  "id": 3, "email": "student@gapp.nthu.edu.tw", "name": "Student",
  "role": "consumer", "lang": "zh_TW", "stall_ids": [],
  "cash_banned": false, "no_show_count": 0
}
```

401 when there is no valid session.

### `POST /api/auth/logout`
Ends the session and clears the cookie. 204.

### `POST /api/auth/dev/login`
Local sign-in for demos — `{"email": "...", "role": "consumer"}`. Returns
204 and sets the cookie.

Only available when `DEV_LOGIN_ENABLED=true`, and never in production. When
`role` is omitted the normal role rules apply: an approved vendor address
becomes a vendor, an address in `ADMIN_EMAILS` becomes an administrator, and
anything else falls back to a consumer.

## Events (SSE)

### `GET /api/events`
A `text/event-stream` that pushes live updates. The client subscribes with
`EventSource`; the session cookie authenticates the connection.

Channels: `public`, `user:{id}`, `stall:{id}`, `admin`.
Event names: `stock.updated`, `slot.updated`, `ticket.status`, `order.paid`,
`group.updated`, `notification`.

A `: keepalive` comment is sent every 15 seconds so proxies do not drop an
idle connection.

## Catalogue (public)

Reading the menu needs no session -- anybody can browse.

### `GET /api/catalog/filters`
The dietary flags (`veg`, `halal`) and allergens (`peanut`, `dairy`, `gluten`,
`soy`, `shellfish`, `egg`) the catalogue understands.

### `GET /api/catalog/canteens`
Every active canteen with a summary of its stalls:

```json
[{
  "id": 1, "name_en": "Hua-Ling", "name_zh": "華齡餐廳",
  "desc_en": "...", "desc_zh": "...", "image_url": null,
  "stalls": [{ "id": 1, "name_en": "...", "name_zh": "...",
               "image_url": null, "is_open": true, "pause_orders": false,
               "wait_minutes": 12, "next_slot_at": "2026-12-25T11:30:00",
               "is_busy": false, "message": "soon" }]
}]
```

`is_open` is computed from the stall's opening hours (Taiwan time, UTC+8) and
its pause switch.

**The wait times** are what let a student choose between two stalls:

| Field | Meaning |
| --- | --- |
| `wait_minutes` | how long until the stall can hand over the next order |
| `next_slot_at` | the earliest pickup time with room left |
| `is_busy` | true when the wait is more than ten minutes |
| `message` | `soon`, `later`, `full` (no room left) or `closed` |

A **closed** stall reports no wait — quoting "4053 minutes" on a card would
be nonsense — but it still reports when it next opens.

### `GET /api/catalog/stalls/{stall_id}`
One stall with its opening hours. 404 when the stall does not exist.

### `GET /api/catalog/stalls/{stall_id}/menu`
The menu of one stall, grouped by category. Query parameters:

| Parameter | Effect |
| --- | --- |
| `dietary` | comma separated flags the dish must have (`veg`, `halal`) |
| `exclude_allergens` | comma separated allergens to leave out |
| `available_only` | `true` hides sold-out dishes |
| `search` | filters the dishes by name or description |

Hidden dishes never appear here, and a category with nothing left in it is
left out. A sold-out dish still appears, with `is_available: false`.

```json
[{
  "id": 1, "name_en": "Dishes", "name_zh": "餐點",
  "items": [{
    "id": 1, "stall_id": 1, "category_id": 1,
    "name_en": "Chicken Rice", "name_zh": "雞肉飯",
    "desc_en": "", "desc_zh": "", "price_twd": 75, "image_url": null,
    "stock_qty": null, "is_available": true,
    "dietary_flags": ["veg"], "allergens": ["soy"],
    "option_groups": [{
      "id": 1, "name_en": "Spice", "name_zh": "辣度",
      "selection_type": "single", "is_required": true,
      "min_selections": 1, "max_selections": 1,
      "choices": [{ "id": 1, "name_en": "Mild", "name_zh": "微辣",
                    "price_delta_twd": 0, "is_default": true,
                    "is_available": true }]
    }]
  }]
}]
```

### `GET /api/catalog/search?q=chicken&limit=20`
Searches every menu for a dish name. Hidden dishes are never returned.

## Vendor (menu management)

These endpoints need a **vendor** or **admin** session -- a consumer gets
403. A vendor may only change the stalls they are a member of; an
administrator may change any stall. Every change publishes a
`menu.updated` event on the SSE stream.

### `GET /api/vendor/stalls`
The stalls this account may manage.

### `GET /api/vendor/menu?stall_id=1`
The menu of one of my stalls, grouped by category, **including the dishes I
have hidden** -- the vendor has to see them to be able to bring them back.

### `POST /api/vendor/menu-items` — 201
```json
{ "stall_id": 1, "name_en": "Braised Pork Rice", "name_zh": "滷肉飯",
  "price_twd": 80, "desc_en": "", "desc_zh": "", "category_id": null,
  "image_url": null, "stock_qty": null, "is_available": true,
  "dietary_flags": [], "allergens": ["soy"] }
```
`stock_qty` is `null` for "unlimited".

### `PATCH /api/vendor/menu-items/{id}`
Change any of the fields above. Only the fields that are sent are changed.

### `POST /api/vendor/menu-items/{id}/availability`
`{"is_available": false}` -- the sold-out switch. This is what customers see
change immediately.

### `POST /api/vendor/menu-items/{id}/visibility`
`{"is_hidden": true}` hides a dish, `{"is_hidden": false}` brings it back.
Hiding is a soft delete: the row stays in the database so that past receipts
still make sense.

### `POST /api/vendor/menu-items/{id}/option-groups` — 201
```json
{ "menu_item_id": 3, "name_en": "Spice", "name_zh": "辣度",
  "selection_type": "single", "is_required": true,
  "min_selections": 1, "max_selections": 1, "sort_order": 0 }
```

The rules the server enforces (422 when broken):

- a `single` group must have `max_selections` of exactly 1,
- a required group must have `min_selections` of at least 1,
- `max_selections` cannot be below `min_selections`.

### `PATCH /api/vendor/option-groups/{id}`
Change a group. The same rules are checked.

### `DELETE /api/vendor/option-groups/{id}` — 204
Removes the group and its choices.

### `POST /api/vendor/option-groups/{id}/choices` — 201
```json
{ "name_en": "Fried Egg", "name_zh": "加蛋", "price_delta_twd": 15,
  "is_default": false, "is_available": true, "sort_order": 0 }
```

### `PATCH /api/vendor/option-choices/{id}`
### `DELETE /api/vendor/option-choices/{id}` — 204

### `PATCH /api/vendor/stalls/{id}`
```json
{ "desc_en": "...", "desc_zh": "...", "pause_orders": true,
  "hours": [{ "weekday": 0, "open_time": "11:30",
              "close_time": "13:30", "is_closed": false }] }
```
`weekday` is 0 (Monday) to 6 (Sunday). A paused stall is no longer open and
stops accepting orders.

### Pictures

A vendor may upload one picture per dish and one per stall. The server
checks the content type and the size, decodes the file, and writes two
sizes of a fresh JPEG — so the cost is paid on the machine doing the
upload, not on the customer's phone.

| Endpoint | Body | Answer |
| --- | --- | --- |
| `POST /api/vendor/menu-items/{id}/image` | multipart, field `file` | 200 `{"image_url": "/media/menu-items/<uuid>", "sizes": [...]}` |
| `DELETE /api/vendor/menu-items/{id}/image` | — | 204 |
| `POST /api/vendor/stalls/{id}/image` | multipart, field `file` | 200, same shape |
| `DELETE /api/vendor/stalls/{id}/image` | — | 204 |

Only `image/jpeg`, `image/png` and `image/webp` are accepted, and the file
must be under 8 MB. The upload is re-encoded, which drops the EXIF block
and anything else hidden in the original.

#### The image URL convention

`image_url` holds the **base** path. The concrete file is the base plus a
size suffix:

```
/media/menu-items/1f0c…-960.jpg     ← image_url + "-960.jpg"
/media/menu-items/1f0c…-320.jpg     ← image_url + "-320.jpg"
```

The convention lives in `backend/app/services/media.py` and
`frontend/src/api/media.ts`. A value that does **not** start with `/media/`
is an ordinary external URL and is used as it is.

The files are served from `backend/media/` at `/media/`, with
`Cache-Control: public, max-age=31536000, immutable` (the name changes
whenever the picture changes) and `X-Content-Type-Options: nosniff`.

## The cart

The cart lives on the server, so it survives a reload. It needs a session.

### `GET /api/cart`
```json
{ "canteen_id": 1, "canteen_name_en": "Hua-Ling", "canteen_name_zh": "華齡餐廳",
  "items": [{ "id": 4, "menu_item_id": 1, "stall_id": 1,
              "name_en": "Chicken Rice", "name_zh": "雞肉飯", "quantity": 2,
              "unit_price_twd": 75, "options_total_twd": 0,
              "line_total_twd": 150, "options": [], "note": "" }],
  "subtotal_twd": 150, "options_total_twd": 0, "total_twd": 150 }
```

### `POST /api/cart/items`
`{"menu_item_id": 1, "quantity": 2, "choice_ids": [3], "note": ""}`

The prices come from the database, never from the client. The option groups
are checked here too: a required group has to be answered, and a
single-choice group takes exactly one. 409 when the dish is sold out, or
when the cart already holds food from another canteen.

### `PATCH /api/cart/items/{id}`
`{"quantity": 3, "choice_ids": [3]}`

### `DELETE /api/cart/items/{id}`
### `DELETE /api/cart`

## The group orders (團購)

A group is one pickup time, one deadline and a link other people can
join. There are two ways it can be paid for:

* **everyone pays** (the default) — each member checks out their own
  dishes with LINE Pay, as an ordinary order tagged with the group. The
  stall sees it once the money has changed hands. Anybody who has not
  paid by the deadline is dropped.
* **my treat** — the members put their dishes in the group and the host
  pays for the lot, once. The app then works out who owes what; the
  repayment is between friends, and the group only keeps the tick that
  says it happened.

A group hangs off **one pickup slot**, so it is collected at one counter
at one time. The deadline is never later than fifteen minutes before the
pickup.

### `GET /api/groups`
The groups I am in, newest first.

### `POST /api/groups` — 201
`{"pickup_slot_id": 12, "mode": "individual", "lead_minutes": 15}`

`mode` is `individual` or `host_pays`. `lead_minutes` is how long before
the pickup the group closes; it is never less than fifteen. 409 when the
pickup time is too soon.

### `GET /api/groups/{code}`
The group: the stall, the collection time, the deadline and the seconds
left, the members and whether they have paid.

```json
{ "code": "F1DCT8", "status": "open", "mode": "individual",
  "canteen_name_en": "Shui Mu", "stall_name_en": "Noodles & Soups",
  "pickup_at": "2026-12-26T11:50:00", "deadline_at": "2026-12-26T11:35:00",
  "seconds_left": 1592, "is_open": true, "is_host": true, "is_member": true,
  "member_count": 2,
  "members": [{ "user_id": 12, "name": "Host", "is_host": true,
                "status": "joined", "share_twd": 0, "owed_twd": 95,
                "paid_at": null, "repaid_at": null, "order_code": null,
                "items": [{ "name_en": "Beef Noodle Soup", "quantity": 1,
                            "line_total_twd": 95 }] }],
  "paid_total_twd": 0, "owed_total_twd": 95, "my_share_twd": 95,
  "can_pay": true, "can_cancel": true }
```

### `POST /api/groups/{code}/join`
Joins the group. The food a member orders from then goes into the
group's cart, not their own.

### `POST /api/groups/{code}/leave` — 204
Leaves the group. 409 when they have already paid: the stall is cooking
their food, and there are no refunds.

### `POST /api/groups/{code}/cancel`
Cancels the group. Only the host may.

### `POST /api/groups/{code}/repay`
Says that I have paid the host back. Only in *my treat* mode, and only
after the host has paid.

### `GET /api/groups/{code}/cart`
What I have put in this group.

### `POST /api/groups/{code}/cart/items` — 201
`{"menu_item_id": 11, "quantity": 2, "choice_ids": [101]}`

Only dishes from the group's own stall: a group is collected at one
counter.

### `PATCH /api/groups/{code}/cart/items/{id}`
### `DELETE /api/groups/{code}/cart/items/{id}`
### `DELETE /api/groups/{code}/cart`

### `POST /api/groups/{code}/checkout`
Pays for the group. In *everyone pays* mode a member pays for their own
share; in *my treat* mode the host pays for everybody at once. The
answer is the ordinary order view with `payment_url` added, so the
customer goes to LINE Pay and comes back to their receipt.

A group is settled with one payment for everybody, so cash is not
offered here.

## The pickup times

### `GET /api/catalog/stalls/{id}/slots`
The times the customer can pick, with the room left in each. Only the
stall's opening hours are offered.

```json
[{ "id": 12, "slot_start": "2026-12-25T11:00:00", "capacity": 20,
   "taken_count": 0, "reserved_count": 1, "free_slots": 19, "is_closed": false }]
```

## The checkout

### `POST /api/orders`
```json
{ "payment_method": "linepay", "slot_ids": { "1": 12, "3": 14 } }
```
`slot_ids` maps each stall in the cart to its pickup time.

The server recomputes every total from the database, splits the cart into
one ticket per stall, and creates the **ten-minute hold** that reserves the
items and the slots. 409 when a dish has gone, when the cart is empty, or
when a pickup time has no room left.

For a **cash** order the receipt comes straight back. For **LINE Pay** the
answer carries `payment_url` — the customer goes there to approve the
payment.

```json
{ "code": "OU-7K3M9Q4", "payment_status": "unpaid", "total_twd": 245,
  "hold_seconds_left": 597,
  "tickets": [{ "id": 3, "stall_id": 1, "status": "pending",
                "total_twd": 150, "pickup_number": null,
                "pickup_label": null, "items": [] }] }
```

### `GET /api/orders/{code}`
The receipt. One of the customer's own orders only — somebody else's code
is a 404.

### `GET /api/orders`
The order history, newest first.

### `GET /api/orders/spending`
`{"total_twd": 1245, "order_count": 6}` — the spending tracker.

## The payments

### `GET /api/payments/linepay/confirm`
LINE Pay sends the customer back here. The server **re-checks the hold**
before confirming: an expired hold is never confirmed, because there are
no refunds. The browser is then sent on to `/orders/{code}`.

### `POST /api/webhooks/linepay`
LINE Pay tells us that a payment was made. The signature over the raw body
is checked, and the order is settled. This covers the case where the
customer closed the browser before approving.

## The vendor queue

The orders waiting for a stall. Needs a vendor or admin session; a vendor
only ever sees their own stall.

### `GET /api/vendor/queue?stall_id=1`
```json
[{ "id": 3, "order_id": 2, "order_code": "OU-7K3M9Q4", "status": "cash_due",
   "payment_method": "cash", "payment_status": "cash_due", "total_twd": 150,
   "pickup_number": 1, "pickup_label": "FR-1",
   "pickup_at": "2026-12-25T11:00:00",
   "no_show_earliest_at": "2026-12-25T11:40:00",
   "can_mark_no_show": false,
   "customer": { "name": "Student", "is_new": true, "no_show_count": 0 },
   "items": [{ "name_en": "Chicken Rice", "name_zh": "雞肉飯", "quantity": 2,
               "options": [], "note": "" }] }]
```

`can_mark_no_show` is false until 30 minutes after the pickup time.

### `PATCH /api/vendor/tickets/{id}/status`
`{"status": "cooking"}` — the status may only be `cooking`, `ready` or
`picked_up`, and only forwards:

```
paid | cash_due -> cooking -> ready -> picked_up
```

409 for a move that is not allowed. There are **no refunds**, so nothing
ever goes backwards and a `picked_up` ticket is finished.

### `POST /api/vendor/tickets/{id}/no-show`
`{"reason": "..."}` — only a **cash** order, and only 30 minutes after the
pickup time. The first one warns the customer; the second one stops them
paying with cash.

## The cash rules

Checked on the server when the order is created:

- a customer with a cash ban may not pay with cash — LINE Pay still works
  and the account is never closed (403),
- only **one** unpaid cash order at a time (409),
- a cash order may not be more than the spending cap, `CASH_SPENDING_CAP_TWD`
  (409).

## The notifications

### `GET /api/notifications`
The notifications of the signed-in customer, newest first.

### `POST /api/admin/no-shows/{id}/revert`
Undo a mistaken no-show mark. The count goes down with it.

### `POST /api/admin/users/{id}/lift-cash-ban`
Put cash back for a customer who was banned. Both actions go to the audit
log.

### The vendor accounts

An address may sign in as a vendor, and it belongs to **one stall** — so
two vendors can work in different stalls.

| Endpoint | Body | Notes |
| --- | --- | --- |
| `GET /api/admin/vendor-accounts` | — | every vendor account, with its stall |
| `POST /api/admin/vendor-accounts` | `{"email": "...", "stall_id": 3}` | 201; 409 when the address is already a vendor |
| `PATCH /api/admin/vendor-accounts/{id}` | `{"stall_id": 4}` | moves the vendor to another stall |
| `DELETE /api/admin/vendor-accounts/{id}` | — | 204; the vendor loses the stall too |

### The stalls

The **canteens are fixed** — NTHU has three, so they cannot be added or
removed. The administrator works with the stalls inside them.

| Endpoint | Body | Notes |
| --- | --- | --- |
| `GET /api/admin/canteens` | — | every canteen with all of its stalls, the hidden ones included |
| `POST /api/admin/stalls` | `{"canteen_id": 1, "name_en": "...", "name_zh": "..."}` | 201 |
| `PATCH /api/admin/stalls/{id}` | `{"hidden": true}` | hides the stall from the customers; the vendor still sees it |
| `DELETE /api/admin/stalls/{id}` | — | 204; **409** when the stall has already served orders — hide it instead |
| `GET /api/admin/stalls/{id}/menu` | — | the menu, for a hidden stall too |

A stall the administrator has hidden is gone from the customers' list, and
its page and menu answer 404. The vendor keeps their stall and their menu,
with a bar telling them the administrator has hidden it.

## Administration

All of these require the `admin` role; a consumer gets 403.

### `GET /api/admin/canteens`
Every canteen with its stalls -- the catalogue screen.

### `POST /api/admin/canteens` — 201
`{"name_en": "Hua-Ling", "name_zh": "華齡餐廳", "desc_en": "", "desc_zh": ""}`

### `PATCH /api/admin/canteens/{id}`
### `POST /api/admin/stalls` — 201
`{"canteen_id": 1, "name_en": "Rice Bowls", "name_zh": "現炒飯"}` — a new
stall gets the default opening hours (Monday to Friday, 11:00–14:00).

### `PATCH /api/admin/stalls/{id}`

### `GET /api/admin/vendor-applications`
Every vendor application, newest first.

### `POST /api/admin/vendor-applications`
`{"email": "...", "stall_id": null, "note": ""}` — adds an address to the
vendor whitelist as `pending`. 201, or 409 when the address is already there.

### `PATCH /api/admin/vendor-applications/{id}`
`{"status": "approved", "stall_id": null, "note": ""}` — approves, rejects or
reassigns a vendor.

### `GET /api/admin/users`
Every account.

### `GET /api/admin/audit-log?limit=50`
The most recent administrative actions.

---

## Still to come (later milestones)

| Milestone | Endpoints |
| --- | --- |
| M2 | `GET /api/catalog/canteens`, `GET /api/catalog/stalls/{id}/menu`, the vendor menu endpoints, the picture uploads |
| M3 | `GET/POST/DELETE /api/cart`, `POST /api/orders`, `GET /api/orders/{code}`, LINE Pay redirect and webhook |
| M4 | `GET /api/vendor/queue`, `PATCH /api/vendor/tickets/{id}/status`, no-show marking |
| M5 | Multi-stall checkout on `POST /api/orders` |
| M6 | `GET /api/catalog/stalls/{id}/slots`, wait times |
| M7 | Done — the group order endpoints are above |
