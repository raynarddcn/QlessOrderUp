# OrderUp — NTHU Canteen Food Preorder App (Project Specification)

## 1. Project Context & Hard Constraints
- **Context:** Year 1 Intro to Programming (I2P) final project for National Tsing Hua University (NTHU). Built entirely with AI assistance (Claude Code).
- **Language Constraint:** Repository **must be >50% Python** as measured by GitHub Linguist (byte count, where HTML/CSS/JS/Vue count against Python).
- **UI/Device Targets:**
  - **Consumers:** Mobile-first web UI (students order on phones).
  - **Vendors:** Tablet / large-screen web UI (order queue & menu management).
  - **Design Goal:** Must look clean and modern to compete visually with another team building a similar app. **Do NOT use NiceGUI.**
- **Payments:** Must have **LINE Pay Sandbox** integrated and working end-to-end (plus Cash mode).
- **No Refunds:** Paid orders are final. No refund workflow.
- **Bilingual:** English and Traditional Chinese (EN/CN) support.

---

## 2. Tech Stack & Deployment Plan
- **Backend:** Python + **FastAPI** (handles auth, business logic, real-time updates, menu/search/filtering, inventory holds, and LINE Pay API calls).
- **Database:** Single shared **SQLite** database (normalized tables tagged by `user_id` / `stall_id`; no per-user databases; skip Redis).
- **Frontend:** Lightweight, modern web framework — **NOT NiceGUI**.
  - *Recommended to protect the >50% Python rule:* **FastAPI + Jinja2 templates + HTMX + Tailwind CSS (CDN)** (with minimal Alpine.js if needed). Keeps frontend bytes tiny while delivering a modern mobile/tablet UI.
  - *Note to Claude Code:* Confirm this frontend choice with the user before scaffolding, and keep custom JS/CSS minimal so Python stays comfortably above 50%.
- **Deployment Roadmap:** Localhost development → laptop-as-server for demo (via HTTPS tunnel like Cloudflare Tunnel / ngrok so phones can access it) → optional VPS later.

---

## 3. Roles & Authentication
### Roles (3 total)
1. **Admin (Developers):** Creates canteens/stalls, approves vendor accounts, lifts cash bans, undoes mistaken no-shows.
2. **Vendor:** Manages their assigned stall's menu, stock, hours, and orders. Multiple staff accounts can share one stall.
3. **Consumer:** NTHU students and faculty. *(Note: A group order "host" is not a separate role—just the consumer who created that group order.)*

### Authentication Flow
- **Method:** Free **Google OAuth 2.0** (preferred over custom password hashing/OTP to avoid spam-folder issues and password storage).
- **Domain & Role Routing:**
  - Approved vendor email (in Admin-managed vendor whitelist, since vendors do not have school emails) → redirect to **Vendor UI**.
  - Admin email → redirect to **Admin UI**.
  - Verified `@gapp.nthu.edu.tw` email → redirect to **Consumer UI**.
  - Anyone else → **Rejected**.
- **Early Validation Checklist:** Test Google OAuth with a real `@gapp.nthu.edu.tw` account in Week 1 to ensure NTHU's workspace admin doesn't block unverified apps, and verify whether faculty also use `@gapp.nthu.edu.tw`.

---

## 4. Core Features & Business Rules

### Canteen, Stall & Menu Management
- **Hierarchy:** Multiple NTHU Canteens → Multiple Stalls/Vendors per canteen → Menu Items.
- **Vendor Controls:**
  - Add, edit, **hide (soft-delete so past receipts remain intact)**, and toggle **sold out** in real time.
  - Set stall **opening hours** and toggle a **"Pause orders"** switch.
- **Customizable Item Option Groups:** Each menu item can have optional option groups:
  - *Spice* (e.g., None / Mild / Hot — pick one, required)
  - *Size* (e.g., Regular / Large +NT$10 — pick one, required)
  - *Add-ons* (e.g., Egg +NT$15, Rice +NT$10 — pick any)
  - *Leave out* (e.g., Cilantro, Scallion — pick any)
- **Consumer Features:** Browse canteens/stalls, live stock visibility, digital receipt with **pickup number**, order history, and total spending tracker.

### Multi-Stall Ordering (Key Differentiator)
- **One cart per canteen** (cannot mix two different canteens in one cart).
- **One checkout → Multiple stall tickets:** A single checkout creates separate tickets per stall.
- Each stall ticket tracks its own independent status: `Paid` (or `Cash due`) → `Cooking` → `Ready` → `Picked up` (plus `No-show` for cash).
- Unpaid items stay in the cart (never silently wiped).
- Stalls only see a ticket **after payment is confirmed**.
- For cash mode, the customer pays at each stall individually.

### LINE Pay Sandbox & No-Refund Hold Flow
- **Security:** Calculate all totals strictly on the Python backend; never commit the LINE Pay Channel Secret to GitHub (`.env` only).
- **Pre-Payment Hold (Required because there are no refunds):**
  1. Verify stall is open, items are in stock, and selected time slot has capacity → lock/hold items & slot for **10 minutes**.
  2. Customer approves payment in LINE Pay Sandbox.
  3. Server rechecks that the 10-minute hold is still valid, then calls LINE Pay's `Confirm` API. If expired, abort and do **not** confirm.
  4. Once confirmed, the order is **final** (no vendor reject button; display a clear "All paid orders are final" warning before checkout). Out-of-stock edge cases after payment are resolved at the counter.

### Cash Mode & No-Show Enforcement
- **Limits:** Max **1 unpaid cash order** at a time per user + a spending cap.
- **No-Show Penalty (Ban cash only, never the account):**
  - Vendors can mark a cash order as `No-show` **30 minutes after pickup time**.
  - **1st no-show:** Warning.
  - **2nd no-show:** Cash payment disabled for that user (LINE Pay remains available).
  - **Admin override:** Admin can lift cash bans and revert mistaken no-show marks.

---

## 5. Standout Features (Differentiators)
1. **Multi-Stall Single Checkout:** One canteen, one payment, separate per-stall tickets and live statuses.
2. **Pickup Time Slots:** 10-minute slots with vendor-configured order caps; full slots are greyed out.
3. **Live Wait Times:** Display each stall's earliest available time slot so students can avoid long queues.
4. **Dietary & Allergen Filters:** Vegetarian, Halal, and Allergens in EN/CN, explicitly labeled *"as reported by the vendor"*.
5. **Shared-Link Group Orders (團購) — LINE Pay Sandbox Only:**
   - Host selects canteen, pickup time, and order deadline, then shares a join link.
   - **Default (Individual Pay):** Each participant adds items and pays their own share via the link. Anyone unpaid at the deadline is excluded. Each paid share is stored as a normal order linked by a shared `group_id`.
   - **Optional ("My Treat" Mode):** Host pays for the whole group; app generates a per-person "who owes what" breakdown.

---

## 6. Recommended Build Order (Cut from Bottom if Time Runs Short)
1. Database schema + Sign-in (Google OAuth) & role routing (Admin / Vendor / Consumer)
2. Vendor menu management with option groups & soft-delete/sold-out toggles
3. Single-stall ordering + 10-minute inventory hold + LINE Pay Sandbox flow
4. Vendor order queue screen (tablet layout) + cash mode & no-show rules
5. Multi-stall cart (single canteen, split stall tickets)
6. 10-minute pickup time slots & live wait-time display
7. Shared-link group orders (團購), dietary filters, and EN/CN bilingual UI

---

## 7. Instructions for Claude Code
- Before writing any UI screens, **propose the exact SQLite database schema** (tables, foreign keys, hold/expiration fields, group order linking) and confirm the frontend stack with the user.