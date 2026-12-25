"""Vendor endpoints -- menu management for the stalls a vendor works at.

The rules live in ``services.menu``; this module only moves data in and out
and turns the service errors into HTTP responses.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_staff
from app.core.errors import NotFoundError, ValidationError
from app.db.session import get_db
from app.models.user import User
from app.schemas.menu import (
    AvailabilityUpdate,
    HideUpdate,
    MenuItemCreate,
    MenuItemUpdate,
    OptionChoiceCreate,
    OptionChoiceUpdate,
    OptionGroupCreate,
    OptionGroupUpdate,
    StallUpdate,
)
from app.schemas.queue import NoShowMark, TicketStatusUpdate
from app.services import media, menu, order as order_service, queue

router = APIRouter(
    prefix="/api/vendor",
    tags=["vendor"],
    dependencies=[Depends(require_staff)],
)


@router.get("/stalls")
def my_stalls(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    """The stalls this account may manage."""
    return menu.vendor_stalls(db, user)


@router.get("/menu")
def my_menu(
    stall_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """The menu of one of my stalls, including the dishes I have hidden."""
    menu.resolve_stall(db, user, stall_id)
    return menu.vendor_menu(db, stall_id)


@router.post("/menu-items", status_code=201)
def create_item(
    payload: MenuItemCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Add a dish to my menu."""
    stall = menu.resolve_stall(db, user, payload.stall_id)
    item = menu.create_item(db, stall, payload.model_dump())
    return _item_payload(item)


def _item_payload(item) -> dict:
    """The public shape of one dish."""
    from app.core.jsonio import loads_list

    return {
        "id": item.id,
        "stall_id": item.stall_id,
        "category_id": item.category_id,
        "name_en": item.name_en,
        "name_zh": item.name_zh,
        "desc_en": item.desc_en,
        "desc_zh": item.desc_zh,
        "price_twd": item.price_twd,
        "image_url": item.image_url,
        "stock_qty": item.stock_qty,
        "is_available": item.is_available,
        "is_hidden": item.is_hidden,
        "dietary_flags": loads_list(item.dietary_flags),
        "allergens": loads_list(item.allergens),
    }


@router.patch("/menu-items/{item_id}")
def update_item(
    item_id: int,
    payload: MenuItemUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Change a dish."""
    item = menu.resolve_item(db, user, item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    updated = menu.update_item(
        db, stall, item, payload.model_dump(exclude_unset=True)
    )
    return _item_payload(updated)


@router.post("/menu-items/{item_id}/availability")
def set_availability(
    item_id: int,
    payload: AvailabilityUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """The sold-out switch -- this is what the customers see immediately."""
    item = menu.resolve_item(db, user, item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    updated = menu.set_availability(db, stall, item, payload.is_available)
    return _item_payload(updated)


@router.post("/menu-items/{item_id}/visibility")
def set_visibility(
    item_id: int,
    payload: HideUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Hide a dish (soft delete) or bring it back."""
    item = menu.resolve_item(db, user, item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    updated = menu.set_hidden(db, stall, item, payload.is_hidden)
    return _item_payload(updated)


@router.post("/menu-items/{item_id}/option-groups", status_code=201)
def create_option_group(
    item_id: int,
    payload: OptionGroupCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Attach an option group to one of my dishes."""
    item = menu.resolve_item(db, user, item_id)
    if payload.menu_item_id != item.id:
        raise NotFoundError("That option group does not belong to this dish.")
    stall = menu.resolve_stall(db, user, item.stall_id)
    group = menu.create_option_group(db, stall, item, payload.model_dump())
    return {
        "id": group.id,
        "menu_item_id": group.menu_item_id,
        "name_en": group.name_en,
        "name_zh": group.name_zh,
        "selection_type": group.selection_type,
        "is_required": group.is_required,
        "min_selections": group.min_selections,
        "max_selections": group.max_selections,
        "sort_order": group.sort_order,
    }


@router.patch("/option-groups/{group_id}")
def update_option_group(
    group_id: int,
    payload: OptionGroupUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Change an option group."""
    group = menu.resolve_group(db, user, group_id)
    item = menu.resolve_item(db, user, group.menu_item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    updated = menu.update_option_group(
        db, stall, group, payload.model_dump(exclude_unset=True)
    )
    return {
        "id": updated.id,
        "menu_item_id": updated.menu_item_id,
        "name_en": updated.name_en,
        "name_zh": updated.name_zh,
        "selection_type": updated.selection_type,
        "is_required": updated.is_required,
        "min_selections": updated.min_selections,
        "max_selections": updated.max_selections,
        "sort_order": updated.sort_order,
    }


@router.delete("/option-groups/{group_id}", status_code=204)
def delete_option_group(
    group_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Remove an option group and its choices."""
    group = menu.resolve_group(db, user, group_id)
    item = menu.resolve_item(db, user, group.menu_item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    menu.delete_option_group(db, stall, group)
    return Response(status_code=204)


@router.post("/option-groups/{group_id}/choices", status_code=201)
def create_choice(
    group_id: int,
    payload: OptionChoiceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Add a choice to an option group."""
    group = menu.resolve_group(db, user, group_id)
    item = menu.resolve_item(db, user, group.menu_item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    choice = menu.create_choice(db, stall, group, payload.model_dump())
    return _choice_payload(choice)


@router.patch("/option-choices/{choice_id}")
def update_choice(
    choice_id: int,
    payload: OptionChoiceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Change a choice."""
    choice = menu.resolve_choice(db, user, choice_id)
    group = menu.resolve_group(db, user, choice.option_group_id)
    item = menu.resolve_item(db, user, group.menu_item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    updated = menu.update_choice(
        db, stall, choice, payload.model_dump(exclude_unset=True)
    )
    return _choice_payload(updated)


@router.delete("/option-choices/{choice_id}", status_code=204)
def delete_choice(
    choice_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Remove a choice."""
    choice = menu.resolve_choice(db, user, choice_id)
    group = menu.resolve_group(db, user, choice.option_group_id)
    item = menu.resolve_item(db, user, group.menu_item_id)
    stall = menu.resolve_stall(db, user, item.stall_id)
    menu.delete_choice(db, stall, choice)
    return Response(status_code=204)


def _choice_payload(choice) -> dict:
    """The public shape of one choice."""
    return {
        "id": choice.id,
        "option_group_id": choice.option_group_id,
        "name_en": choice.name_en,
        "name_zh": choice.name_zh,
        "price_delta_twd": choice.price_delta_twd,
        "is_default": choice.is_default,
        "is_available": choice.is_available,
        "sort_order": choice.sort_order,
    }


# --- The order queue ------------------------------------------------------


@router.get("/queue")
def my_queue(
    stall_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """The orders waiting for my stall."""
    stalls = queue.my_stall_ids(db, user)
    if not stalls:
        return []
    if stall_id is not None:
        menu.resolve_stall(db, user, stall_id)
        stalls = [stall_id]
    return queue.queue_for_stall(db, stalls[0])


@router.patch("/tickets/{ticket_id}/status")
def move_ticket(
    ticket_id: int,
    payload: TicketStatusUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Move a ticket along: cooking, ready, picked up."""
    ticket = menu.resolve_ticket(db, user, ticket_id)
    updated = order_service.move_ticket(db, ticket, payload.status)

    if payload.status == "ready":
        from app.services import notification as notification_service

        notification_service.notify(
            db,
            updated.order.user_id,
            type="order.ready",
            title_en="Your order is ready",
            title_zh="您的餐點好了",
            body_en=f"Order {updated.order.code} is ready for pickup.",
            body_zh=f"訂單 {updated.order.code} 可以取餐了。",
            order_id=updated.order_id,
            ticket_id=updated.id,
        )

    return {"id": updated.id, "status": updated.status}


@router.post("/tickets/{ticket_id}/no-show")
def mark_no_show(
    ticket_id: int,
    payload: NoShowMark,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Mark a cash order as a no-show."""
    ticket = menu.resolve_ticket(db, user, ticket_id)
    updated = order_service.mark_no_show(db, ticket, user, payload.reason)
    return {"id": updated.id, "status": updated.status}


@router.patch("/stalls/{stall_id}")
def update_stall(
    stall_id: int,
    payload: StallUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Change my stall's description, opening hours or pause switch."""
    stall = menu.resolve_stall(db, user, stall_id)
    updated = menu.update_stall(db, stall, payload.model_dump(exclude_unset=True))
    return {
        "id": updated.id,
        "name_en": updated.name_en,
        "name_zh": updated.name_zh,
        "desc_en": updated.desc_en,
        "desc_zh": updated.desc_zh,
        "pause_orders": updated.pause_orders,
    }


# --- Pictures -------------------------------------------------------------


async def _read_upload(upload: UploadFile) -> bytes:
    """Read the uploaded file, refusing anything that is not an image."""
    if upload.content_type not in media.ALLOWED_TYPES:
        raise ValidationError(
            "Only JPEG, PNG and WebP pictures can be uploaded.",
            details={"content_type": upload.content_type},
        )
    return await upload.read()


@router.post("/menu-items/{item_id}/image")
async def upload_item_image(
    item_id: int,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Attach a photo to one of my dishes."""
    item = menu.resolve_item(db, user, item_id)
    payload = await _read_upload(file)
    base = media.set_image(item, "menu-item", payload)
    db.commit()
    db.refresh(item)
    return {"image_url": base, "sizes": media.sizes_for(base)}


@router.delete("/menu-items/{item_id}/image")
def delete_item_image(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Remove the photo from one of my dishes."""
    item = menu.resolve_item(db, user, item_id)
    media.clear_image(item)
    db.commit()
    return Response(status_code=204)


@router.post("/stalls/{stall_id}/image")
async def upload_stall_image(
    stall_id: int,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Attach a photo to my stall."""
    stall = menu.resolve_stall(db, user, stall_id)
    payload = await _read_upload(file)
    base = media.set_image(stall, "stall", payload)
    db.commit()
    db.refresh(stall)
    return {"image_url": base, "sizes": media.sizes_for(base)}


@router.delete("/stalls/{stall_id}/image")
def delete_stall_image(
    stall_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Remove the photo from my stall."""
    stall = menu.resolve_stall(db, user, stall_id)
    media.clear_image(stall)
    db.commit()
    return Response(status_code=204)
