# Database schema — OrderUp

Single shared SQLite database (`backend/app.db`).
`PRAGMA foreign_keys=ON`, WAL journal, `busy_timeout=5000`.

Rules that apply to every table:

- **Money is integer TWD** (`*_twd`). LINE Pay rejects decimals.
- **Timestamps are UTC ISO-8601** strings.
- **Bilingual content** uses paired `*_en` / `*_zh` columns.
- **Soft delete instead of hard delete** — `menu_items.is_hidden` keeps past
  receipts intact.

---

## Identity and roles

### `users`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `google_sub` | TEXT UNIQUE | Google subject id; NULL for dev accounts |
| `email` | TEXT UNIQUE NOT NULL | |
| `email_verified` | BOOLEAN | Google's `email_verified` claim |
| `name` | TEXT | Display name |
| `role` | TEXT CHECK('admin','vendor','consumer') | Resolved at sign-in |
| `lang` | TEXT DEFAULT 'en' | `en` or `zh_TW` |
| `cash_banned` | BOOLEAN DEFAULT 0 | Cash payment disabled |
| `no_show_count` | INTEGER DEFAULT 0 | Active no-shows |
| `is_active` | BOOLEAN DEFAULT 1 | Admin can deactivate |
| `created_at`, `last_login_at` | TEXT | |

### `sessions`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | TEXT PK | Opaque random token stored in the cookie |
| `user_id` | INTEGER FK users | |
| `created_at`, `expires_at`, `revoked_at` | TEXT | Admin can revoke a session |

### `vendor_applications`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `email` | TEXT | The vendor's Google account |
| `stall_id` | INTEGER FK stalls, NULL | Stall the vendor is assigned to |
| `status` | TEXT CHECK('pending','approved','rejected') | |
| `note` | TEXT | Admin note |
| `reviewed_by` | INTEGER FK users | |
| `reviewed_at`, `created_at` | TEXT | |

### `stall_members`
| Column | Type | Notes |
| --- | --- | --- |
| `stall_id` | INTEGER FK stalls | PK part 1 |
| `user_id` | INTEGER FK users | PK part 2 |
| `staff_role` | TEXT | `owner` / `staff` |

## Catalog

### `canteens`
`id` PK, `name_en`, `name_zh`, `desc_en`, `desc_zh`, `image_url`,
`is_active`, `sort_order`, `created_at`

### `stalls`
`id` PK, `canteen_id` FK, `name_en`, `name_zh`, `desc_en`, `desc_zh`,
`image_url`, `is_active`, `pause_orders` (bool), `slot_interval_minutes`
(default 10), `slot_capacity` (default 20), `slot_horizon_days` (default 3),
`created_at`

### `stall_hours`
`id` PK, `stall_id` FK, `weekday` (0–6), `open_time`, `close_time`,
`is_closed` — one row per open weekday.

### `menu_categories`
`id` PK, `stall_id` FK, `name_en`, `name_zh`, `sort_order`

### `menu_items`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `stall_id` | INTEGER FK | |
| `category_id` | INTEGER FK menu_categories, NULL | |
| `name_en`, `name_zh` | TEXT | |
| `desc_en`, `desc_zh` | TEXT | |
| `price_twd` | INTEGER | Base price |
| `image_url` | TEXT | |
| `stock_qty` | INTEGER NULL | NULL means unlimited |
| `is_available` | BOOLEAN | "Sold out" toggle |
| `is_hidden` | BOOLEAN | Soft delete |
| `dietary_flags` | JSON | `["veg","halal"]` |
| `allergens` | JSON | `["peanut","dairy","gluten","soy","shellfish"]` |
| `created_at`, `updated_at` | TEXT | |

### `option_groups`
`id` PK, `menu_item_id` FK, `name_en`, `name_zh`,
`selection_type` CHECK('single','multiple'), `is_required`, `min_selections`,
`max_selections`, `sort_order`

Examples: *Spice* (single, required), *Size* (single, required),
*Add-ons* (multiple), *Leave out* (multiple).

### `option_choices`
`id` PK, `option_group_id` FK, `name_en`, `name_zh`, `price_delta_twd`
(integer, may be negative), `is_default`, `is_available`, `sort_order`

## Cart, holds and slots

### `carts`
`id` PK, `user_id` FK, `canteen_id` FK, `group_id` FK group_orders NULL,
`status` CHECK('active','converted','abandoned'), `created_at`, `updated_at`

> One active cart per user. A cart may only contain items from **one
> stall** — the food is collected at one counter, so switching stalls
> requires clearing the cart. A cart with a `group_id` belongs to a 團購, so
> the food a member orders for the group is kept apart from the food they
> order for themselves.

### `cart_items`
`id` PK, `cart_id` FK, `menu_item_id` FK, `stall_id` FK, `qty`, `note`,
`created_at`

### `cart_item_choices`
`id` PK, `cart_item_id` FK, `option_group_id` FK, `option_choice_id` FK,
`price_delta_twd`

### `holds`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `user_id` | INTEGER FK | |
| `canteen_id` | INTEGER FK | |
| `status` | TEXT CHECK('active','committed','released','expired') | |
| `expires_at` | TEXT | 10 minutes after creation |
| `created_at` | TEXT | |

### `hold_items`
`id` PK, `hold_id` FK, `menu_item_id` FK, `qty`

### `hold_slots`
`id` PK, `hold_id` FK, `pickup_slot_id` FK

### `pickup_slots`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `stall_id` | INTEGER FK | UNIQUE with `slot_start` |
| `slot_start` | TEXT | 10-minute boundary |
| `capacity` | INTEGER | Max orders for the slot |
| `reserved_count` | INTEGER | Slots held by active holds |
| `taken_count` | INTEGER | Slots taken by paid orders |
| `is_closed` | BOOLEAN | Vendor closed the slot |

> Free slots = `capacity - taken_count - (active holds on this slot)`.

## Orders and payment

### `orders`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `code` | TEXT UNIQUE | Human order code, e.g. `OU-4F2A91` |
| `user_id` | INTEGER FK | |
| `canteen_id` | INTEGER FK | |
| `group_id` | INTEGER FK group_orders, NULL | Set for 團購 orders |
| `payment_method` | TEXT CHECK('linepay','cash') | |
| `payment_status` | TEXT CHECK('unpaid','paid','cash_due','failed','expired','refused') | |
| `status` | TEXT CHECK('pending_payment','confirmed','completed','cancelled') | |
| `subtotal_twd`, `options_total_twd`, `total_twd` | INTEGER | Server-computed |
| `hold_expires_at` | TEXT | |
| `paid_at`, `pickup_deadline_at`, `created_at` | TEXT | |

### `tickets`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | |
| `order_id` | INTEGER FK | |
| `stall_id` | INTEGER FK | **One ticket per stall per checkout** |
| `status` | TEXT CHECK('pending','paid','cash_due','cooking','ready','picked_up','no_show','cancelled') | |
| `subtotal_twd`, `total_twd` | INTEGER | |
| `pickup_number` | INTEGER | Per stall, per day |
| `pickup_slot_id` | INTEGER FK pickup_slots | The pickup time this ticket was booked for |
| `ready_at`, `picked_up_at`, `no_show_at` | TEXT | |

Status machine:

```
LINE Pay : paid -> cooking -> ready -> picked_up
Cash     : cash_due -> cooking -> ready -> picked_up
                                    \-> no_show  (vendor, 30 min after pickup time)
```

Paid tickets never move backwards and are never cancelled by a vendor.

### `ticket_items`
`id` PK, `ticket_id` FK, `menu_item_id` FK, `added_by` FK users NULL,
`name_en`, `name_zh` (snapshot),
`unit_price_twd` (snapshot), `qty`, `note`, `options_json` (snapshot of the
selected options and their price deltas)

> Snapshots keep receipts correct even after the vendor renames or hides an
> item. `added_by` says who ordered which dish, so the kitchen can bag a
> host-paid group order by name.

### `payments`
`id` PK, `order_id` FK, `provider` CHECK('linepay','cash'),
`provider_payment_id`, `provider_txn_id`, `amount_twd`,
`status` CHECK('initiated','pending','confirmed','failed','expired'),
`request_payload` JSON, `response_payload` JSON, `created_at`, `confirmed_at`

### `stall_pickup_counters`
`stall_id` FK, `service_date`, `last_number` — composite PK.

### `no_show_events`
`id` PK, `ticket_id` FK, `user_id` FK, `reported_by` FK users, `reason`,
`is_active` (an admin can revert the mark), `created_at`, `reverted_by`,
`reverted_at`

### `app_config`
`key` PK, `value` JSON — admin-tunable values such as the cash spending cap.

## Group orders (團購)

### `group_orders`
`id` PK, `join_code` UNIQUE, `host_user_id` FK, `canteen_id` FK,
`pickup_slot_id` FK, `mode` CHECK('individual','host_pays'), `deadline_at`,
`status` CHECK('open','closed','completed','cancelled'), `created_at`

> The pickup slot names the stall, and the stall names the canteen: a group
> is collected at one counter at one time. The deadline is never later than
> fifteen minutes before the pickup, so everybody has a fair chance to pay.

### `group_participants`
`id` PK, `group_id` FK, `user_id` FK, `order_id` FK NULL, `share_twd`,
`paid_at`, `repaid_at` NULL, `status` CHECK('joined','paid','excluded'),
UNIQUE(`group_id`,`user_id`)

> Default mode is **individual pay**: every participant pays their own share,
> and anyone who has not paid by the deadline is excluded. "My Treat" mode
> has the host pay the whole total, with the per-person breakdown generated
> from `share_twd`; `repaid_at` is the tick that says a member has paid the
> host back.

## Supporting tables

### `notifications`
`id` PK, `user_id` FK, `order_id` FK NULL, `ticket_id` FK NULL, `type`,
`title_en`, `title_zh`, `body_en`, `body_zh`, `is_read`, `created_at`

### `audit_log`
`id` PK, `actor_user_id` FK, `action`, `target_type`, `target_id`,
`detail` JSON, `created_at` — admin actions (vendor approval, cash ban
lift, no-show revert).

### `request_metrics`
`id` PK, `bucket_at` (minute), `method`, `route`, `status_code`,
`duration_ms_sum`, `count` — aggregated by middleware for the admin load
panel.

---

## Rules enforced in code, not only in the schema

- A cart cannot mix canteens — checked on every cart mutation.
- Vendors see a ticket only after payment is confirmed (or as `cash_due`).
- A hold is re-validated when the payment is confirmed; an expired hold
  aborts the confirmation.
- Cash mode: at most one unpaid cash order per user, and a spending cap.
- The second no-show disables **cash only** — LINE Pay keeps working and the
  account is never banned.
