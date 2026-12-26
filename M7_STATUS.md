# M7 status — group orders (團購)

**Status:** complete · **Branch:** `main`

M7 is the **group order**: a group of friends orders from the same stall
and collects at the same time. It is the last of the milestones in the
build spec, and it closes the loop the spec describes in §6:

> **Group, everyone pays (default).** Host picks canteen, pickup time and
> deadline (at least 15 minutes before pickup). Each member checks out
> their own items with LINE Pay as a normal order tagged with the group. It
> reaches the stall once paid. Unpaid carts are dropped at the deadline.
>
> **Group, my treat.** Members add to a shared cart. The host pays once
> before the deadline. The app shows who owes what; repayment is between
> friends.

---

## What is implemented

### Two ways to pay

| | Everyone pays | My treat |
| --- | --- | --- |
| Who pays | Each member pays for their own dishes with LINE Pay | The host pays for the lot, once |
| What the app shows | Who has paid and who has not | What each member owes the host |
| Settling up | Nothing | Between friends, afterwards |

The mode is chosen when the group is started and never changes.

### A group hangs off one pickup slot

A group is collected at **one counter at one time**, so the group's
pickup slot names the stall, and the stall names the canteen. The group
page shows the stall, the collection time, the deadline and the seconds
left on a countdown.

The **deadline** is never later than fifteen minutes before the pickup, so
everybody has a fair chance to pay. When it passes, the sweeper that
already releases the expired holds also closes the groups: anybody who has
not paid is dropped from the group and their group cart is emptied. The
stall only ever cooks for the people who paid.

### The group cart

A cart now belongs to a group as well as to a person, so the food a
member orders for the group is kept apart from the food they order for
themselves. The group page shows *your group order* with its own total,
and the ordinary cart bar stays out of the way on a group page.

Only dishes from the group's own stall go into the group cart: a group is
collected at one counter.

### "My treat" and who owes what

In *my treat* mode the host taps **Pay for everybody** and pays the whole
lot in one go. The server pools the group carts of everybody who ordered
something, and the order records **whose dish is whose** (`ticket_items.added_by`),
so the kitchen can still bag them by name. Each member's share is
recorded on the group, and the group page has a tab per person with their
subtotal.

The money itself moves between friends, outside the app. The group only
keeps the tick that says it happened — **I have paid the host back** — so
the host does not have to ask.

### The share link

The group has a six-character code, so the host can read it out loud, and
a link to share. A link opened inside **LINE's own browser** cannot sign
in with Google, so the app shows an **Open in your browser** link, which
hands the page to the real browser. The shared link carries the
`openExternalBrowser=1` parameter that LINE needs.

### No cash

A group is settled with one payment for everybody, so **cash is not
offered** for a group order — a cash order is paid at the counter, one
person at a time, and the group needs to know that everybody is in before
the kitchen starts.

---

## The rules that live on the server

| Rule | Where |
| --- | --- |
| The deadline is at least fifteen minutes before the pickup | `services/group.py::create_group` |
| Only the host may pay for a host-paid group | `services/group.py::check_member_can_pay` |
| Only the group's own stall can be ordered from | `services/cart.py::add_item` |
| A member may not order twice in the same group | `services/group.py::check_member_can_pay` |
| A member who has paid cannot leave | `services/group.py::leave_group` |
| The unpaid are dropped when the deadline passes | `services/group.py::expire_groups` |
| The prices come from the database, never from the client | `services/pricing.py` |

---

## What changed in the schema

Three additive columns, in one migration (`c7d3a91f5b2e`):

| Column | Why |
| --- | --- |
| `carts.group_id` | a cart that belongs to a group |
| `ticket_items.added_by` | who ordered which dish, so a host-paid group order can still be bagged by name |
| `group_participants.repaid_at` | the tick that says a member has paid the host back |
| `holds.order_id` | the order a hold belongs to, so the hold is found for the right order when somebody has more than one on the go |

Every existing row keeps working; nothing had to be rewritten.

---

## Two bugs this milestone found

Both were in the ordinary checkout and are now fixed:

- **A refused payment left a half-made order behind.** When LINE Pay
  refused the request, the order and its hold stayed, so the customer
  could not try again for ten minutes. The order is now thrown away when
  the payment never starts: the hold goes back and the cart is still
  there.
- **The cart was not emptied when a LINE Pay order was placed.** It was
  emptied only for cash, so a customer who paid with LINE Pay still saw
  their old basket. The cart is now consumed when the money changes
  hands — not before, so a customer who never finishes the payment keeps
  their basket.

---

## What is left

- The **real LINE Pay sandbox** has still to be verified with working
  sandbox credentials; the merchant id in `.env` is not a sandbox
  merchant, so the payment step answers *1104: merchant not found*. The
  group flow is covered by tests with a mocked provider.
- The vendor's queue does not yet show **whose** dish is whose on a
  host-paid group ticket; the data is there (`ticket_items.added_by`),
  the display is not.
