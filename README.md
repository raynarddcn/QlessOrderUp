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

- `docs/schema.md` — the database schema, table by table
- `docs/api.md` — the HTTP API contract
- `docs/linepay-sandbox.md` — LINE Pay sandbox reference
- `docs/demo-runbook.md` — demo and deployment steps
