"""Cart, hold, slot and order models."""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Boolean,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import Timestamp, utcnow

CartStatus = Enum("active", "converted", "abandoned", name="cart_status", native_enum=False)
HoldStatus = Enum("active", "committed", "released", "expired", name="hold_status", native_enum=False)
PaymentMethod = Enum("linepay", "cash", name="payment_method", native_enum=False)
PaymentStatus = Enum(
    "unpaid", "paid", "cash_due", "failed", "expired", "refused",
    name="order_payment_status", native_enum=False,
)
OrderStatus = Enum(
    "pending_payment", "confirmed", "completed", "cancelled",
    name="order_status", native_enum=False,
)
TicketStatus = Enum(
    "pending", "paid", "cash_due", "cooking", "ready", "picked_up", "no_show", "cancelled",
    name="ticket_status", native_enum=False,
)


class Cart(Base):
    """A user's shopping cart.

    One active cart per user, and it may only ever contain items from a
    single canteen.
    """

    __tablename__ = "carts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    canteen_id: Mapped[int] = mapped_column(
        ForeignKey("canteens.id", ondelete="CASCADE"), nullable=False
    )
    # Set when the cart belongs to a group order. The group keeps its own
    # cart, so a member's group dishes stay apart from their own.
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("group_orders.id", ondelete="CASCADE"), index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(CartStatus, default="active", nullable=False, index=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)
    updated_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, onupdate=utcnow, nullable=False)

    items: Mapped[list[CartItem]] = relationship(
        back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(Base):
    """One line in a cart."""

    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cart_id: Mapped[int] = mapped_column(
        ForeignKey("carts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    menu_item_id: Mapped[int] = mapped_column(
        ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False
    )
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    qty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    cart: Mapped[Cart] = relationship(back_populates="items")
    choices: Mapped[list[CartItemChoice]] = relationship(
        back_populates="cart_item", cascade="all, delete-orphan"
    )


class CartItemChoice(Base):
    """One selected option on a cart line."""

    __tablename__ = "cart_item_choices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cart_item_id: Mapped[int] = mapped_column(
        ForeignKey("cart_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    option_group_id: Mapped[int] = mapped_column(ForeignKey("option_groups.id"), nullable=False)
    option_choice_id: Mapped[int] = mapped_column(ForeignKey("option_choices.id"), nullable=False)
    price_delta_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    cart_item: Mapped[CartItem] = relationship(back_populates="choices")


class PickupSlot(Base):
    """A ten-minute window in which orders can be collected."""

    __tablename__ = "pickup_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    slot_start: Mapped[Any] = mapped_column(Timestamp, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    reserved_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    taken_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        UniqueConstraint("stall_id", "slot_start", name="uq_pickup_slot_start"),
    )

    @property
    def free_slots(self) -> int:
        """Capacity left once paid orders and active holds are counted."""
        return max(self.capacity - self.taken_count - self.reserved_count, 0)


class Hold(Base):
    """A short reservation of stock and slot capacity made before payment.

    Holds last ten minutes. Because the project has no refunds, the hold is
    what stops two customers buying the last portion of the same dish.
    """

    __tablename__ = "holds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    canteen_id: Mapped[int] = mapped_column(ForeignKey("canteens.id"), nullable=False)
    # The order this hold belongs to. It is what makes the hold findable
    # when the same person has more than one order on the go.
    order_id: Mapped[int | None] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(HoldStatus, default="active", nullable=False, index=True)
    expires_at: Mapped[Any] = mapped_column(Timestamp, nullable=False, index=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    items: Mapped[list[HoldItem]] = relationship(
        back_populates="hold", cascade="all, delete-orphan"
    )
    slots: Mapped[list[HoldSlot]] = relationship(
        back_populates="hold", cascade="all, delete-orphan"
    )


class HoldItem(Base):
    """A reserved item inside a hold."""

    __tablename__ = "hold_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hold_id: Mapped[int] = mapped_column(
        ForeignKey("holds.id", ondelete="CASCADE"), index=True, nullable=False
    )
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    hold: Mapped[Hold] = relationship(back_populates="items")


class HoldSlot(Base):
    """A pickup slot reserved by a hold."""

    __tablename__ = "hold_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hold_id: Mapped[int] = mapped_column(
        ForeignKey("holds.id", ondelete="CASCADE"), index=True, nullable=False
    )
    pickup_slot_id: Mapped[int] = mapped_column(ForeignKey("pickup_slots.id"), nullable=False)

    hold: Mapped[Hold] = relationship(back_populates="slots")


class Order(Base):
    """One checkout.

    A checkout can span several stalls; it then produces one ticket per
    stall (see :class:`Ticket`).
    """

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    canteen_id: Mapped[int] = mapped_column(ForeignKey("canteens.id"), nullable=False)
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("group_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    payment_method: Mapped[str] = mapped_column(PaymentMethod, nullable=False)
    payment_status: Mapped[str] = mapped_column(
        PaymentStatus, default="unpaid", nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(OrderStatus, default="pending_payment", nullable=False)
    subtotal_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    options_total_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hold_expires_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    paid_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    pickup_deadline_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    tickets: Mapped[list[Ticket]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[list[Payment]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class Ticket(Base):
    """The kitchen's view of one stall's part of an order.

    Each ticket moves through its own independent status.
    """

    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(TicketStatus, default="pending", nullable=False, index=True)
    subtotal_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pickup_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The pickup time this ticket was booked for. The vendor needs it to
    # know when the food is late, and the no-show rule ("30 minutes after
    # the pickup time") is measured from it.
    pickup_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("pickup_slots.id", ondelete="SET NULL", name="fk_tickets_pickup_slot"),
        nullable=True,
        index=True,
    )
    ready_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    picked_up_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    no_show_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)

    order: Mapped[Order] = relationship(back_populates="tickets")
    items: Mapped[list[TicketItem]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )
    pickup_slot: Mapped[PickupSlot | None] = relationship()


class TicketItem(Base):
    """One ordered line, with a snapshot of what was ordered.

    The name, price and options are copied at order time so the receipt stays
    correct even after the vendor renames or removes the item.
    """

    __tablename__ = "ticket_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    menu_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("menu_items.id", ondelete="SET NULL"), nullable=True
    )
    # Who ordered this line. In a group order where the host pays for
    # everybody, the kitchen still needs to know whose dish is whose.
    added_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    unit_price_twd: Mapped[int] = mapped_column(Integer, nullable=False)
    qty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    options_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    ticket: Mapped[Ticket] = relationship(back_populates="items")


class StallPickupCounter(Base):
    """The daily pickup-number counter for a stall."""

    __tablename__ = "stall_pickup_counters"

    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), primary_key=True
    )
    service_date: Mapped[str] = mapped_column(String(10), primary_key=True)  # YYYY-MM-DD
    last_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class NoShowEvent(Base):
    """A recorded no-show.

    The first one warns, the second disables cash payment for that user.
    An administrator can revert a mistaken mark.
    """

    __tablename__ = "no_show_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    reported_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)
    reverted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reverted_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)


class Payment(Base):
    """One attempt to pay for an order."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider: Mapped[str] = mapped_column(PaymentMethod, nullable=False)
    provider_payment_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    provider_txn_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    amount_twd: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        Enum(
            "initiated", "pending", "confirmed", "failed", "expired",
            name="payment_status", native_enum=False,
        ),
        default="initiated",
        nullable=False,
    )
    request_payload: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    response_payload: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)
    confirmed_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)

    order: Mapped[Order] = relationship(back_populates="payments")
