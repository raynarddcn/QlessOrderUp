# Demo runbook

How to run OrderUp for the team, for the graders, and from a phone.

## 1. Prepare the machine

```bash
mise install          # Python 3.12 and Node 22, pinned in mise.toml
mise run setup        # virtualenv, backend deps, npm install, .env
mise run seed         # migrations + the starter catalogue
```

Fill in `.env`:

```
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
ADMIN_EMAILS=<your email>
DEV_LOGIN_ENABLED=true        # local demos only
```

## 2. Run it

### Two servers (for development)

```bash
mise run dev
```

- FastAPI on <http://localhost:8000> (API docs at `/docs`)
- Vite on <http://localhost:5173> (the interface, with hot reload)

Set `FRONTEND_BASE_URL=http://localhost:5173` in `.env` for this mode.

### One server (for the demo)

```bash
mise run build        # compiles the SPA into backend/app/static
mise run dev-api      # FastAPI serves the API and the interface on :8000
```

Open <http://localhost:8000>. Leave `FRONTEND_BASE_URL` empty for this mode.

## 3. Sign in

With Google OAuth configured, the sign-in button works for accounts the
OAuth client allows. While the client is still in **Testing** mode only
accounts under *Test users* in the Google Cloud console can sign in.

The demo login (`DEV_LOGIN_ENABLED=true`) signs in without Google and
applies exactly the same role rules:

| Address | Role |
| --- | --- |
| `raynarddcn@users.noreply.github.com` | administrator (it is in `ADMIN_EMAILS`) |
| `chef@gapp.nthu.edu.tw` | vendor, once an administrator approves it |
| `student@gapp.nthu.edu.tw` | consumer |

To make somebody a vendor:

1. sign in as the administrator, open **Admin → Vendor approvals**
2. add the address and approve it
3. the address now signs in as a vendor (and is attached to the stall it was
   approved for)

## 4. From a phone

The phone cannot reach `localhost`, so put the server behind a tunnel:

```bash
mise run build
mise run dev-api
cloudflared tunnel --url http://localhost:8000
```

Open the tunnel URL on the phone. It is HTTPS, so the session cookie is
marked secure automatically. Two things to adjust:

- add the tunnel URL to the OAuth client's authorised redirect URIs
  (`<tunnel>/api/auth/google/callback`),
- set `PUBLIC_BASE_URL` to the tunnel URL and restart the server, so the
  redirect URI the app asks Google for matches.

## 5. The demo script

1. **Browse** — the canteen list, a stall, its menu with the dietary filters
   and the allergen labels.
2. **Vendor** — sign in as the vendor on a tablet-sized window: mark a dish as
   sold out, hide one, change a price, add an option group.
3. **Live update** — keep the customer page open in another window; the
   sold-out switch shows up there immediately over the event stream.
4. **Administrator** — approve a vendor, look at the audit log.

## 6. Before you present

```bash
mise run check        # tests, type-check, language ratio
mise run check-demo   # the whole flow against the running server
```

`check-demo` walks the flow end to end, including the live event, and puts
the data back the way it found it.
