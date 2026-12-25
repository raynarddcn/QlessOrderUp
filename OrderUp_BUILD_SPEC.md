# OrderUp build spec

A food preorder web app for NTHU canteens. Intro to Programming (year 1) final project.

## 0. Instructions for the AI

1. Read this whole file before writing code.
2. If code already exists, audit it first. List what you will keep, fix and replace, and what stack it uses. Ask before changing the stack or rewriting the backend.
3. Build one phase at a time (section 12). Run it, test it, report, then stop and wait.
4. Do not add features that are not listed. There is **no refund system**.
5. If something is unclear, ask. Do not guess silently.
6. Never commit secrets.

## 1. Hard constraints

- At least 50% Python as counted by GitHub. Write all HTML in Python.
- Working LINE Pay **sandbox** (Online API v4). Never call the production host.
- Google sign-in. Students and faculty must use `@gapp.nthu.edu.tw`.
- Consumers use **phones**. Vendors use **tablets** or larger.
- Lightweight: no React, Vue, Node build or NiceGUI.
- Mock images are **CSS gradients**. No photos, no image files.
- Money is integer TWD. Time zone is always `Asia/Taipei`.
- Languages: English and Traditional Chinese (zh-Hant).

## 2. Stack

| Part | Choice |
|---|---|
| Language | Python 3.12+ |
| Server | FastAPI + Uvicorn, **one worker** |
| HTML | htpy 26.5.1 |
| Interactivity | htmx **2.0.10** (do not use htmx 4 syntax) |
| Styling | Tailwind CSS 4 standalone CLI + daisyUI 5 |
| Database | SQLite (WAL mode) + SQLModel |
| Sign-in | Authlib (Google OpenID Connect), signed session cookie |
| HTTP client | httpx |
| Tests | pytest |

- Load htmx from `https://cdn.jsdelivr.net/npm/htmx.org@2.0.10/dist/htmx.min.js`.
- Pin exact versions in `requirements.txt`. Skip releases newer than 14 days.
- In htpy, always style with `class_="..."`. Do not use the CSS selector shorthand, which breaks on classes like `py-1.5`.
- Write every Tailwind class name in full. Never build one by joining strings.
- Custom JavaScript lives in one small `static/app.js`.

```
app/
  main.py  config.py  db.py  models.py  auth.py  i18n.py
  services/   holds.py  slots.py  linepay.py  cart.py  cash.py
  routes/     consumer.py  vendor.py  admin.py  payments.py  groups.py
  ui/         layout.py  components.py  consumer.py  vendor.py  admin.py
  static/     app.js
styles/input.css
tools/setup_css.py
seed.py
tests/
```

`tools/setup_css.py` downloads the Tailwind CLI and `daisyui.mjs`, `daisyui-theme.mjs` for Windows, macOS or Linux, at pinned versions, then builds `app/static/app.css`. Put the binary, both `.mjs` files and `app.css` in `.gitignore`.

```css
/* styles/input.css */
@import "tailwindcss";
@source "../app/**/*.py";
@source not "./daisyui{,*}.mjs";
@plugin "./daisyui.mjs";
@plugin "./daisyui-theme.mjs" {
  name: "orderup";
  default: true;
  color-scheme: light;
  --color-primary: #0f766e;
  --color-primary-content: #ffffff;
  --color-neutral: #0f172a;
  --color-neutral-content: #ffffff;
  --color-base-100: #ffffff;
  --color-base-200: #f8fafc;
  --color-base-300: #e2e8f0;
  --color-base-content: #0f172a;
}
```

## 3. UI rules (highest priority)

### 3.1 Page shell

Every consumer page uses **one** shared layout function. No page or card sets its own page width.

```
┌──────────────────────────┐
│ Top bar        (sticky)  │  full screen width, 56px
├──────────────────────────┤
│ Banner (optional)        │  full width, edge to edge
│ Content, 16px sides      │  every card is 100% of this
│                          │
├──────────────────────────┤
│ Cart bar (menu pages)    │  above the tab bar
│ Home  Cart  Orders  Me   │  fixed, full width
└──────────────────────────┘
```

- `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">`
- Below 768px: everything spans 100% of the screen.
- 768px and up: content is centered, max 960px, menu lists in 2 columns. Bar backgrounds stay full width; their contents align with the content.
- No fixed pixel widths. No horizontal page scroll. Only chip rows may scroll sideways.
- Pad the bottom of the content so nothing hides behind the fixed bars, including `env(safe-area-inset-bottom)`.
- Use `100dvh`, not `100vh`. Tap targets are at least 44×44px. Body text at least 15px; inputs 16px.
- Grey text must still be readable (contrast 4.5:1 or better).
- System fonts, including `PingFang TC` and `Microsoft JhengHei`.

### 3.2 Bars

**Top bar:** logo on Home, otherwise a back arrow and page title (stall pages have no title, since the banner names the stall). On the right, one language button showing the language you switch **to** (`中` or `EN`). No logout here and no unlabelled status dots.

**Tab bar:** icon plus label for Home, Cart (count badge), Orders, Me. Active tab is highlighted. Shown on all consumer pages except sign-in and payment.

**Cart bar:** "View cart · 2 items · NT$180". Only on canteen and stall pages, only when the cart has items.

**Active order strip:** on Home, a dark strip such as "A-012 · Cooking". Tapping opens the order.

### 3.3 Home

- Active order strip (if any).
- Canteen chips.
- Full-width stall rows: gradient thumbnail, name, canteen, Open or Closed, earliest pickup time.
- Filter chips: Vegetarian, Halal, and "Without: egg, peanut, ...".

### 3.4 Stall page

```
┌──────────────────────────┐
│ ←                     EN │
│▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓│ gradient, 128px, full width
│▓ 現炒飯                 ▓│ name and canteen on the banner
│▓ 華齡餐廳               ▓│
│ 休息中 · 11:00–14:00  ⌄ │ one info row
│ [Rice] [Noodles] [Drinks]│ category chips
│ ▓▓ 素食飯         NT$70 │
│ ▓▓ 素食           [＋]  │
└──────────────────────────┘
```

- Status appears **once**.
- Show today's hours only. The arrow opens the week, with equal days merged: "Mon–Fri 11:00–14:00".
- Make banner text readable with a soft scrim behind it.

**Menu row:** 88px gradient square, name, dietary tags, stock only when 5 or fewer left, price, add button. **Never** list options on the row. Sold out rows are greyed with no add button.

**Closed stall:** the menu is still visible. If there is a pickup slot later today, show "Preorder for 11:00" and allow ordering. Otherwise disable add and show when it next opens. A paused stall also disables add.

### 3.5 Item sheet

Tapping a row or add button opens a bottom sheet, max height 90dvh, scrolling inside.

- Gradient header, name, price, dietary tags, "Allergens as reported by the vendor".
- One section per option group. "Pick one" uses radios; "Pick any" uses checkboxes. Each choice is a full-width 48px row with its extra price.
- Required groups are marked and checked before adding.
- Note field (100 characters), quantity stepper.
- Sticky bottom button with the live total: "Add · NT$95".
- Adding from another canteen asks before clearing the cart.

### 3.6 Cart and checkout

- Items grouped by stall, each with its chosen options, stepper and remove.
- Pickup time chips. Full slots are greyed out.
- Payment: LINE Pay or Cash. If cash is not allowed, grey it out and say why.
- Above the button: "Paid orders are final. No refunds."
- Button names the action: "Pay NT$180 with LINE Pay" or "Place cash order".

### 3.7 Orders, group and profile

- **Orders:** active orders first, with a large pickup number per stall and status steps (Paid or Cash due, Cooking, Ready, Picked up). Then history. Show spending this month and all time.
- **Group:** canteen, pickup time, deadline countdown, share button, members and paid state. In "My treat" mode, one tab per person with their subtotal and a "paid me back" tick.
- **Me:** name, email, language, cash status, my group orders, sign out.

### 3.8 Vendor (tablet, landscape first)

- Top bar: stall name, Pause orders toggle, Enable sound button, tabs Orders, Menu, Settings.
- **Orders:** three columns, New, Cooking, Ready. Each ticket shows a large pickup number, pickup time, items, options, notes, and "Collect NT$X" for cash. One large next-step button. "No-show" appears 30 minutes after pickup time for cash orders.
- Below 900px, the columns become three tabs.
- **Menu:** add, edit, hide, mark sold out, set stock. Edit option groups and choices. Hide instead of delete.
- **Settings:** weekly hours, prep minutes, orders per 10-minute slot.

### 3.9 Gradients and states

- Keep the existing mock gradients. If there are none, define 6 soft gradient class strings and pick by `id % 6`, so each item keeps its colour.
- Every list has an empty state with a next step. Every button shows loading and cannot be double-tapped. Errors say what happened and what to do.
- All interface text comes from `i18n.py`. Menu names have `name_en` and `name_zh`; fall back to the other if one is empty.

### 3.10 UI acceptance check

Check at 360, 390, 430 and 768px (vendor also 1024px). Use Playwright screenshots if possible. Fail the page if:

- The top bar, banner, cards or bottom bars have mismatched left and right edges.
- Anything scrolls sideways or hides behind a bar.
- Closed or Open appears twice.
- Option text is crammed onto a menu row.
- There is no way to reach Orders or Me in one tap.

## 4. Roles and sign-in

- Roles: `consumer`, `vendor`, `admin`.
- Scopes: `openid email profile`. Require `email_verified`.
- Order of checks: email in `staff_access` gives vendor or admin (any domain); else email ending exactly `@gapp.nthu.edu.tw` gives consumer; else reject with an explanation.
- Seed admins from `ADMIN_EMAILS`.
- Build the redirect URI from `BASE_URL`, not from the request.
- Remember the page the user wanted (same-site relative paths only) and return there after sign-in.
- Google blocks sign-in inside LINE's browser. If the user agent contains `Line/`, show "Open in your browser" linking to the same URL with `openExternalBrowser=1`. Add that parameter to every shared group link.
- Check the role on the server for every route. A vendor can only touch their own stall.

## 5. Data model

| Table | Main fields |
|---|---|
| user | google_sub, email, name, role, lang, cash_strikes, cash_blocked |
| staff_access | email, role, stall_id |
| canteen | name_en, name_zh |
| stall | canteen_id, names, code letter, paused, prep_minutes, slot_limit |
| stall_hours | stall_id, weekday, opens, closes |
| menu_item | stall_id, names, category, price, stock (null = unlimited), sold_out, hidden, vegetarian, halal, allergens |
| option_group | item_id, names, min_select, max_select |
| option_choice | group_id, names, extra_price, available |
| cart_item | user_id, group_id?, item_id, qty, choice_ids, note |
| checkout | user_id, group_id?, pickup_at, total, method, payment_status, hold_expires_at, order_ref, transaction_id (string), return_token |
| ticket | checkout_id, stall_id, pickup_number, status, cash_collected |
| ticket_item | ticket_id, added_by, item name, options and unit price copied at order time, qty, note |
| group_order | code (random), host_id, canteen_id, pickup_at, deadline, mode (own or treat) |
| group_member | group_id, user_id, repaid |

`seed.py` creates 2 canteens, 4 stalls and 4 items each, with options. Label it as demo data.

## 6. Business rules

**Slots.** 10 minutes each, within opening hours, no earlier than now plus prep time. Preorder is for today only. A slot is full at the stall's `slot_limit`, counting live holds and placed orders. A multi-stall order needs room at every stall. "Wait time" is the earliest free slot.

**Cart.** Stored on the server, one canteen at a time. The server calculates every price.

**Holds.** At checkout, under one global lock: check stall, stock and slot, subtract stock, create a `pending` checkout that expires in 10 minutes. Expiry or cancel returns the stock. Run the expiry cleanup before availability checks and every 30 seconds.

**Order flow.** Payment status: `pending`, `confirming`, `paid`, `cash_due`, `expired`, `cancelled`. Ticket status: `new`, `cooking`, `ready`, `picked_up`, `no_show`, `cancelled`. Vendors see tickets only when `paid` or `cash_due`. Vendors cannot reject a placed order. Pickup numbers are per stall per day, such as `A-012`.

**Cash.** Allowed for single orders, not group orders. One open cash order per user, max NT$300 (configurable). Customers may cancel while every ticket is `new`. First no-show warns; second sets `cash_blocked`. LINE Pay still works. Admin can undo. With several stalls, pay each stall its own amount.

**Group, everyone pays (default).** Host picks canteen, pickup time and deadline (at least 15 minutes before pickup). Each member checks out their own items with LINE Pay as a normal order tagged with the group. It reaches the stall once paid. Unpaid carts are dropped at the deadline.

**Group, my treat.** Members add to a shared cart. The host pays once before the deadline. The app shows who owes what; repayment is between friends.

## 7. LINE Pay sandbox

Host: `https://sandbox-api-pay.line.me`

1. Create the hold.
2. `POST /v4/payments/request` with `amount`, `currency: "TWD"`, unique `orderId`, one `packages` entry per stall (id, amount, products with name, quantity, price including extras), and `redirectUrls`. Package amounts must add up to `amount`.
3. `confirmUrl` is `{BASE_URL}/pay/confirm?t={return_token}`; also set a `cancelUrl`.
4. Save `transactionId` as a string and redirect to `info.paymentUrl.web`.
5. On return, find the checkout by token. **Do not require login**, since the phone may return in another browser.
6. If already paid, show the receipt. If expired, do **not** confirm; say no payment was taken. Otherwise set `confirming` (cleanup must skip it).
7. `POST /v4/payments/{transactionId}/confirm` with the same `amount` and `currency`, timeout at least 40 seconds.
8. `returnCode == "0000"` means paid: create pickup numbers, clear the cart, show the receipt.
9. On timeout or an unclear result, check with `GET /v4/payments?orderId=...` before marking anything failed.

```python
import base64, hashlib, hmac, json, uuid
import httpx

def linepay_post(cfg, path: str, body: dict, timeout: float) -> dict:
    nonce = str(uuid.uuid4())
    data = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    message = cfg.secret + path + data + nonce
    signature = base64.b64encode(
        hmac.new(cfg.secret.encode(), message.encode(), hashlib.sha256).digest()
    ).decode()
    headers = {
        "Content-Type": "application/json",
        "X-LINE-ChannelId": cfg.channel_id,
        "X-LINE-Authorization-Nonce": nonce,
        "X-LINE-Authorization": signature,
    }
    # Send exactly the bytes that were signed.
    response = httpx.post(cfg.host + path, content=data.encode(),
                          headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()
```

For GET, sign `secret + path + query_string + nonce`, with no `?` in the query string.

## 8. Live updates

htmx polling every 5 seconds on the vendor board and active order pages, only while the tab is visible:
`hx-trigger="every 5s [document.visibilityState === 'visible']"`.
The vendor taps "Enable sound" once; then a new ticket beeps. Alerts work only while the page is open.

## 9. Security

- Secrets only in `.env`; commit `.env.example`.
- Session cookie: HttpOnly, SameSite=Lax, Secure when `BASE_URL` is HTTPS.
- CSRF token on every POST, including htmx requests.
- Validate all input on the server. htpy escapes text; never mark user text as safe.
- No debug or fake-login routes.

## 10. Setup and running

```
BASE_URL=http://localhost:8000
SESSION_SECRET=
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
LINEPAY_CHANNEL_ID=
LINEPAY_CHANNEL_SECRET=
ADMIN_EMAILS=
```

The README must give these steps for Windows and macOS: virtual environment, install, `python tools/setup_css.py`, `python seed.py`, run.

- **Laptop only:** `BASE_URL=http://localhost:8000`. Add `http://localhost:8000/auth/callback` in Google Cloud.
- **Phones and tablets (laptop as server):** run an ngrok tunnel on your free dev domain. Set `BASE_URL` to that HTTPS address, add its `/auth/callback` in Google Cloud, and open the app only through it. A LAN IP such as `192.168.x.x` will not work for Google sign-in. Disable laptop sleep.
- **VPS later:** a domain, Caddy for HTTPS, a systemd service, one Uvicorn worker with proxy headers, daily SQLite backup.

## 11. Tests

Cover: email rules, role access, price with options, stock and slot limits, hold expiry, double confirm, expired confirm, LINE Pay signature (mock the HTTP call), cash strikes, group deadline.

## 12. Build phases

| Phase | Build | Done when |
|---|---|---|
| 1 | Setup, styles, page shell, all bars, seed data | Section 3.10 passes on Home and stall page |
| 2 | Google sign-in and roles | Each role lands on its own screen |
| 3 | Stall page, item sheet, vendor menu editor | A vendor's new option appears on a phone |
| 4 | Single-stall cart, basic pickup times, holds, LINE Pay | A sandbox payment shows a receipt once |
| 5 | Vendor board, statuses, cash rules | Phone status follows the tablet |
| 6 | Multi-stall cart, slot limits, wait times | Full slots cannot be chosen |
| 7 | Group orders, filters, admin, both languages | Two accounts finish one group order |
