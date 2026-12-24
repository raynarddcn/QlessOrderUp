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
               "image_url": null, "is_open": true, "pause_orders": false }]
}]
```

`is_open` is computed from the stall's opening hours (Taiwan time, UTC+8) and
its pause switch.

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

## Administration

All of these require the `admin` role; a consumer gets 403.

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
| M7 | `POST /api/groups`, `POST /api/groups/{code}/join` |
