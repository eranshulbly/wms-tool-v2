"""Public business logic for the order module.

Creating an order or changing its status publishes the corresponding domain
event via app.shared.events.event_bus so downstream modules (assignment,
inventory) react without being called directly.
"""

from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.catalog import service as catalog_service
from app.modules.inventory import service as inventory_service
from app.modules.inventory.events import PicklistGenerated
from app.modules.order.constants import OrderItemStatus, OrderStatus
from app.modules.order.events import (
    OrderApproved,
    OrderCancelled,
    OrderRejected,
    OrderStatusChanged,
    OrderSubmitted,
)
from app.modules.order.models import Order, OrderItem, OrderStatusHistory
from app.modules.user_auth import service as user_auth_service
from app.shared.events import event_bus


class ValidationError(Exception):
    """Referenced dealer/warehouse/SKU doesn't exist or isn't active."""


class NotFoundError(Exception):
    pass


class InvalidTransitionError(Exception):
    """Requested status change isn't legal from the order's current status."""


CANCELLABLE_FROM = {OrderStatus.SUBMITTED.value, OrderStatus.APPROVED.value}


def _record_status_change(
    db: Session,
    order: Order,
    old_status: str,
    new_status: str,
    changed_by: int | None,
    note: str | None = None,
) -> None:
    db.add(
        OrderStatusHistory(
            order_id=order.order_id,
            from_status=old_status,
            to_status=new_status,
            changed_by=changed_by,
            note=note,
        )
    )
    order.status = new_status


def create_order(
    db: Session,
    *,
    dealer_id: int,
    created_by: int,
    warehouse_id: int | None,
    expected_delivery_date: date | None,
    notes: str | None,
    items: list[dict],
) -> Order:
    if not user_auth_service.dealer_exists(db, dealer_id):
        raise ValidationError(f"dealer {dealer_id} not found or inactive")
    if warehouse_id is not None and not inventory_service.warehouse_exists(db, warehouse_id):
        raise ValidationError(f"warehouse {warehouse_id} not found or inactive")

    order_items: list[OrderItem] = []
    for item in items:
        sku = catalog_service.get_sku(db, item["sku_id"])
        if sku is None or not sku.is_active:
            raise ValidationError(f"sku {item['sku_id']} not found or inactive")
        order_items.append(
            OrderItem(
                sku_id=sku.sku_id,
                sku_code=sku.sku_code,
                product_name=sku.name,
                uom=sku.uom,
                quantity_requested=item["quantity_requested"],
                notes=item.get("notes"),
            )
        )

    now = datetime.now(UTC)
    order = Order(
        dealer_id=dealer_id,
        created_by=created_by,
        warehouse_id=warehouse_id,
        status=OrderStatus.SUBMITTED.value,
        notes=notes,
        submitted_at=now,
        expected_delivery_date=expected_delivery_date,
        order_number="PENDING",
        items=order_items,
    )
    db.add(order)
    db.flush()  # assigns order.order_id atomically via the DB identity/sequence
    order.order_number = f"ORD-{order.order_id:06d}"
    db.add(
        OrderStatusHistory(
            order_id=order.order_id,
            from_status=None,
            to_status=OrderStatus.SUBMITTED.value,
            changed_by=created_by,
            note="Order created",
        )
    )
    db.commit()
    db.refresh(order)

    event_bus.publish(OrderSubmitted(order_id=order.order_id, dealer_id=dealer_id))
    return order


def get_order(db: Session, order_id: int) -> Order | None:
    return db.scalar(
        select(Order).where(Order.order_id == order_id).options(selectinload(Order.items))
    )


def list_orders(
    db: Session,
    *,
    status: str | None = None,
    dealer_id: int | None = None,
    warehouse_ids: list[int] | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Order]:
    stmt = select(Order).order_by(Order.created_at.desc()).limit(limit).offset(offset)
    if status:
        stmt = stmt.where(Order.status == status)
    if dealer_id:
        stmt = stmt.where(Order.dealer_id == dealer_id)
    if warehouse_ids is not None:  # data-scoping: a restricted (even empty) list narrows results
        stmt = stmt.where(Order.warehouse_id.in_(warehouse_ids))
    return list(db.scalars(stmt).all())


def approve_order(db: Session, order_id: int, approved_by: int) -> Order:
    order = get_order(db, order_id)
    if order is None:
        raise NotFoundError(f"order {order_id} not found")
    if order.status != OrderStatus.SUBMITTED.value:
        raise InvalidTransitionError(
            f"cannot approve order in status '{order.status}' (must be 'submitted')"
        )
    old_status = order.status
    order.approved_by = approved_by
    order.approved_at = datetime.now(UTC)
    _record_status_change(db, order, old_status, OrderStatus.APPROVED.value, approved_by)

    # Generate the picklist in the SAME transaction as the approval, so an
    # approved order always has a pick plan (no half-done state). Needs a
    # warehouse; orders without one are approved but can't be fulfilled here.
    picklist = None
    if order.warehouse_id is not None:
        picklist = inventory_service.generate_picklist(
            db,
            order_id=order.order_id,
            warehouse_id=order.warehouse_id,
            items=[
                {
                    "sku_id": it.sku_id,
                    "quantity": it.quantity_requested,
                    "sku_code": it.sku_code,
                    "product_name": it.product_name,
                }
                for it in order.items
            ],
            commit=False,
        )

    db.commit()
    db.refresh(order)

    event_bus.publish(OrderApproved(order_id=order.order_id, approved_by=approved_by))
    if picklist is not None:
        event_bus.publish(
            PicklistGenerated(
                picklist_id=picklist.picklist_id,
                order_id=order.order_id,
                warehouse_id=order.warehouse_id,
            )
        )
    event_bus.publish(
        OrderStatusChanged(order_id=order.order_id, old_status=old_status, new_status=order.status)
    )
    return order


def reject_order(db: Session, order_id: int, rejected_by: int, reason: str) -> Order:
    order = get_order(db, order_id)
    if order is None:
        raise NotFoundError(f"order {order_id} not found")
    if order.status != OrderStatus.SUBMITTED.value:
        raise InvalidTransitionError(
            f"cannot reject order in status '{order.status}' (must be 'submitted')"
        )
    old_status = order.status
    order.rejection_reason = reason
    # Who rejected it is recorded in order_status_history.changed_by below —
    # orders.approved_by means "who approved" and must not be reused here.
    _record_status_change(db, order, old_status, OrderStatus.REJECTED.value, rejected_by, reason)
    db.commit()
    db.refresh(order)

    event_bus.publish(
        OrderRejected(order_id=order.order_id, approved_by=rejected_by, reason=reason)
    )
    event_bus.publish(
        OrderStatusChanged(order_id=order.order_id, old_status=old_status, new_status=order.status)
    )
    return order


def cancel_order(db: Session, order_id: int, cancelled_by: int, reason: str | None) -> Order:
    order = get_order(db, order_id)
    if order is None:
        raise NotFoundError(f"order {order_id} not found")
    if order.status not in CANCELLABLE_FROM:
        raise InvalidTransitionError(f"cannot cancel order in status '{order.status}'")
    old_status = order.status
    _record_status_change(db, order, old_status, OrderStatus.CANCELLED.value, cancelled_by, reason)
    db.commit()
    db.refresh(order)

    event_bus.publish(OrderCancelled(order_id=order.order_id))
    event_bus.publish(
        OrderStatusChanged(order_id=order.order_id, old_status=old_status, new_status=order.status)
    )
    return order


def apply_fulfillment(
    db: Session,
    order_id: int,
    picked_by_sku: dict[int, int],
    *,
    changed_by: int | None,
    commit: bool = False,
) -> Order:
    """Sync fulfilment outcomes onto the order after picking. Sets each item's
    quantity_fulfilled + status and moves the order to fulfilled (everything
    picked in full) or partially_fulfilled (any shortfall). Called by
    inventory.complete_picklist inside its transaction, so commit defaults to
    False. Does not publish events (the caller owns the fulfilment event)."""
    order = get_order(db, order_id)
    if order is None:
        raise NotFoundError(f"order {order_id} not found")

    old_status = order.status
    all_full = True
    for item in order.items:
        picked = picked_by_sku.get(item.sku_id, 0)
        item.quantity_fulfilled = picked
        if picked >= item.quantity_requested:
            item.status = OrderItemStatus.FULFILLED.value
        elif picked > 0:
            item.status = OrderItemStatus.PARTIALLY_FULFILLED.value
            all_full = False
        else:
            item.status = OrderItemStatus.SHORT.value
            all_full = False

    new_status = OrderStatus.FULFILLED.value if all_full else OrderStatus.PARTIALLY_FULFILLED.value
    _record_status_change(db, order, old_status, new_status, changed_by, "Picking completed")
    if commit:
        db.commit()
        db.refresh(order)
    return order
