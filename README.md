# QlessOrderUp

**OrderUp** — a canteen food preorder app for National Tsing Hua University.
Order ahead from your phone, skip the queue, and pick up when it is ready.

> The repository is called `QlessOrderUp`; the product is called **OrderUp**
> everywhere the user sees it.

Year 1 Intro to Programming (I2P) final project. Built with FastAPI, SQLite
and a Vue 3 single-page app.

---

## Quick start

```bash
git clone https://github.com/raynarddcn/QlessOrderUp.git
cd QlessOrderUp
mise install        # Python 3.12 + Node 22, pinned in mise.toml
mise run setup      # virtualenv, backend deps, npm install, .env
mise run seed       # database migrations + the starter catalogue
mise run dev        # FastAPI on :8000, Vite on :5173
```

Open <http://localhost:5173>.

`mise` is required — it pins the toolchain so every team member (and every
laptop) runs the exact same versions. Install it with
`winget install jdx.mise` on Windows or `curl https://mise.run | sh`
elsewhere.

### Signing in locally

Google OAuth needs a Google Cloud client (see the configuration table). Until
that is set up, set `DEV_LOGIN_ENABLED=true` in `.env` and use the demo
login on the sign-in page — it applies exactly the same role rules, so an
approved vendor address still becomes a vendor.

## Configuration

Copy `.env.example` to `.env` (the setup task does this for you) and fill in:

| Variable | Needed for |
| --- | --- |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google sign-in |
| `LINE_PAY_CHANNEL_ID` / `LINE_PAY_CHANNEL_SECRET` | LINE Pay sandbox |
| `ADMIN_EMAILS` | Which accounts are administrators |
| `CONSUMER_EMAIL_DOMAINS` | Which email domains may order (default `gapp.nthu.edu.tw`) |
| `DEV_LOGIN_ENABLED` | Local demo login without Google (never enable in production) |

`.env` is gitignored — secrets never enter the repository.

## Commands

| Command | What it does |
| --- | --- |
| `mise run setup` | Prepare the environment |
| `mise run migrate` | Apply the database migrations |
| `mise run seed` | Apply migrations and insert the starter catalogue |
| `mise run dev` | Run both dev servers |
| `mise run build` | Build the SPA into `backend/app/static` |
| `mise run test` | Backend test suite |
| `mise run typecheck` | Vue type-check |
| `mise run ratio` | Check Python is still above 50% of repository bytes |
| `mise run check` | All of the above checks |
| `mise run check-oauth` | Verify the Google OAuth credentials against Google |
| `mise run check-oauth-redirect` | Follow the sign-in redirect and check Google's answer |

### Setting up Google sign-in

1. In the [Google Cloud console](https://console.cloud.google.com/), create an
   **OAuth client ID** of type *Web application*.
2. Add this **authorised redirect URI**:

   ```
   http://localhost:8000/api/auth/google/callback
   ```

   Add the tunnel URL as well when demoing from a phone
   (`https://<your-tunnel>/api/auth/google/callback`).
3. Put the client id and secret in `.env`:

   ```
   GOOGLE_CLIENT_ID=xxxxx.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=xxxxx
   ```

4. Check the wiring:

   ```
   mise run check-oauth              # are the credentials accepted by Google?
   mise run check-oauth-redirect     # does the sign-in redirect work end to end?
   ```

   The first script never prints the secret. The second follows the app's own
   redirect and reports whether Google accepts it.
5. While the client is in **Testing** mode, only accounts listed under
   *Test users* in the console can sign in. Add your own account there
   first — this is the single most common reason a real NTHU account is
   rejected.

`PUBLIC_BASE_URL` must match the address the browser uses, because it is
what the redirect URI is built from. `FRONTEND_BASE_URL` is where the browser
is sent after signing in; leave it empty for the single-port demo, and set it
to `http://localhost:5173` when running the Vite dev server.

## Demoing on a phone

The built app is served by FastAPI itself, so one process and one URL are
enough:

```bash
mise run build
uvicorn app.main:app --app-dir backend --port 8000
cloudflared tunnel --url http://localhost:8000
```

Then open the tunnel URL on the phone. See `docs/demo-runbook.md`.

## Project layout

See `CLAUDE.md` for the full map, the hard constraints and the build order.

## Documentation

- `docs/manual.md` — **the operating manual**: how customers order, how stall
  vendors work the queue, what the administrator does, and what to do when
  something goes wrong
- `docs/schema.md` — the database schema, table by table
- `docs/api.md` — the HTTP API contract
- `docs/linepay-sandbox.md` — LINE Pay sandbox reference
- `docs/demo-runbook.md` — demo and deployment steps
