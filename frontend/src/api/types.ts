/**
 * The shapes the OrderUp API returns.
 *
 * They mirror the JSON in docs/api.md. Menu content is bilingual: the API
 * sends both languages and the interface picks the one the visitor wants.
 */

export interface Choice {
  id: number
  name_en: string
  name_zh: string
  price_delta_twd: number
  is_default: boolean
  is_available: boolean
}

export interface OptionGroup {
  id: number
  name_en: string
  name_zh: string
  selection_type: 'single' | 'multiple'
  is_required: boolean
  min_selections: number
  max_selections: number
  choices: Choice[]
}

export interface MenuItem {
  id: number
  stall_id: number
  category_id: number | null
  name_en: string
  name_zh: string
  desc_en: string
  desc_zh: string
  price_twd: number
  image_url: string | null
  stock_qty: number | null
  is_available: boolean
  dietary_flags: string[]
  allergens: string[]
  option_groups: OptionGroup[]
}

export interface Category {
  id: number | null
  name_en: string
  name_zh: string
  items: MenuItem[]
}

export interface StallSummary {
  id: number
  name_en: string
  name_zh: string
  image_url: string | null
  is_open: boolean
  pause_orders: boolean
  /** How long the customer waits for this stall. */
  wait_minutes: number | null
  next_slot_at: string | null
  is_busy: boolean
  message: string
  /** What this stall serves, so the filters can work. */
  dietary: string[]
  allergens: string[]
  /** Whether it can still take an order, and why not if it cannot. */
  can_order: boolean
  reason: 'open' | 'preorder' | 'closed' | 'paused'
  preorder_for: string | null
  opens_next: string | null
}

export interface Canteen {
  id: number
  name_en: string
  name_zh: string
  desc_en: string
  desc_zh: string
  image_url: string | null
  stalls: StallSummary[]
}

export interface OpeningHour {
  weekday: number
  open_time: string
  close_time: string
  is_closed: boolean
}

export interface Stall {
  id: number
  canteen_id: number
  canteen_name_en: string
  canteen_name_zh: string
  name_en: string
  name_zh: string
  desc_en: string
  desc_zh: string
  image_url: string | null
  is_active: boolean
  pause_orders: boolean
  is_open: boolean
  wait_minutes: number | null
  next_slot_at: string | null
  is_busy: boolean
  message: string
  can_order: boolean
  reason: 'open' | 'preorder' | 'closed' | 'paused'
  preorder_for: string | null
  opens_next: string | null
  hours: OpeningHour[]
}

export interface SearchHit {
  id: number
  name_en: string
  name_zh: string
  price_twd: number
  is_available: boolean
  stall_id: number
  stall_name_en: string
  stall_name_zh: string
  canteen_id: number
}

export interface FilterOptions {
  dietary: string[]
  allergens: string[]
}

/* --- Vendor side ------------------------------------------------------- */

export interface VendorStall {
  id: number
  canteen_id: number
  canteen_name_en: string
  canteen_name_zh: string
  name_en: string
  name_zh: string
  image_url: string | null
  is_active: boolean
  /** Hidden from the customers by an administrator; the vendor still sees it. */
  hidden: boolean
  pause_orders: boolean
  slot_interval_minutes: number
  slot_capacity: number
  slot_horizon_days: number
}

export interface VendorChoice extends Choice {
  sort_order: number
}

export interface VendorOptionGroup extends OptionGroup {
  sort_order: number
  choices: VendorChoice[]
}

export interface VendorMenuItem extends Omit<MenuItem, 'option_groups'> {
  is_hidden: boolean
  option_groups: VendorOptionGroup[]
}

export interface VendorCategory {
  id: number | null
  name_en: string
  name_zh: string
  items: VendorMenuItem[]
}

/* --- Group orders ------------------------------------------------------- */

export type GroupMode = 'individual' | 'host_pays'

export type GroupStatus = 'open' | 'closed' | 'completed' | 'cancelled'

export type ParticipantStatus = 'joined' | 'paid' | 'excluded'

export interface GroupMember {
  user_id: number
  name: string
  is_host: boolean
  is_viewer: boolean
  status: ParticipantStatus
  /** What this member owes, in whole TWD. */
  share_twd: number
  owed_twd: number
  paid_at: string | null
  /** When the member says they have paid the host back. */
  repaid_at: string | null
  order_code: string | null
  items: { name_en: string; name_zh: string; quantity: number; line_total_twd: number }[]
}

export interface Group {
  code: string
  status: GroupStatus
  mode: GroupMode
  canteen_id: number
  canteen_name_en: string
  canteen_name_zh: string
  stall_id: number | null
  stall_name_en: string
  stall_name_zh: string
  pickup_at: string | null
  pickup_slot_id: number | null
  deadline_at: string
  /** How long the group is still open, in seconds. */
  seconds_left: number
  is_open: boolean
  is_host: boolean
  is_member: boolean
  member_count: number
  members: GroupMember[]
  paid_total_twd: number
  owed_total_twd: number
  my_share_twd: number
  can_pay: boolean
  can_cancel: boolean
}
