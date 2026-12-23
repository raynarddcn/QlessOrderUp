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
| M2 | `GET /api/canteens`, `GET /api/stalls/{id}/menu`, vendor menu CRUD, sold-out toggles |
| M3 | `GET/POST/DELETE /api/cart`, `POST /api/orders`, `GET /api/orders/{code}`, LINE Pay redirect and webhook |
| M4 | `GET /api/vendor/queue`, `PATCH /api/vendor/tickets/{id}/status`, no-show marking |
| M5 | Multi-stall checkout on `POST /api/orders` |
| M6 | `GET /api/stalls/{id}/slots`, wait times |
| M7 | `POST /api/groups`, `POST /api/groups/{code}/join` |
