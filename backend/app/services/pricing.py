"""Working out what an order costs.

Every price in this module is read from the database. The client may send
item ids, quantities and option choices -- never prices.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.models.catalog import MenuItem, OptionChoice


@dataclass
class PricedLine:
    """One line of an order, with its price worked out here."""

    menu_item: MenuItem
    quantity: int
    unit_price_twd: int
    options_total_twd: int
    options: list[dict] = field(default_factory=list)

    @property
    def line_total_twd(self) -> int:
        return (self.unit_price_twd + self.options_total_twd) * self.quantity


def _choices_for(db: Session, menu_item: MenuItem, choice_ids: list[int]) -> list[OptionChoice]:
    """The chosen options, checked against the item's groups."""
    groups = {group.id: group for group in menu_item.option_groups}
    valid_ids = {choice.id for group in groups.values() for choice in group.choices}

    chosen: list[OptionChoice] = []
    for choice_id in dict.fromkeys(choice_ids):
        if choice_id not in valid_ids:
            raise ValidationError("One of the chosen options does not belong to this dish.")
        choice = db.get(OptionChoice, choice_id)
        if choice is None or not choice.is_available:
            raise ValidationError("One of the chosen options is not available.")
        chosen.append(choice)

    # Every group has to be satisfied.
    for group in groups.values():
        picked = [choice for choice in chosen if choice.option_group_id == group.id]
        count = len(picked)

        if group.selection_type == "single":
            if count > 1:
                raise ValidationError(f"Only one choice is allowed for '{group.name_en}'.")
            if group.is_required and count != 1:
                raise ValidationError(f"'{group.name_en}' needs a choice.")
        else:
            if count < group.min_selections:
                raise ValidationError(f"'{group.name_en}' needs at least {group.min_selections}.")
            if group.max_selections and count > group.max_selections:
                raise ValidationError(
                    f"'{group.name_en}' allows at most {group.max_selections}."
                )

    return chosen


def price_line(
    db: Session, menu_item: MenuItem, quantity: int, choice_ids: list[int]
) -> PricedLine:
    """The price of one line: the dish plus its option deltas."""
    if quantity < 1:
        raise ValidationError("The quantity has to be at least one.")

    choices = _choices_for(db, menu_item, choice_ids)
    options_total = sum(choice.price_delta_twd for choice in choices)

    return PricedLine(
        menu_item=menu_item,
        quantity=quantity,
        unit_price_twd=menu_item.price_twd,
        options_total_twd=options_total,
        options=[
            {
                "id": choice.id,
                "name_en": choice.name_en,
                "name_zh": choice.name_zh,
                "price_delta_twd": choice.price_delta_twd,
            }
            for choice in choices
        ],
    )
