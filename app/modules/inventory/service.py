"""Public business logic for the inventory module.

Warehouses (master data) + stock tracking. Stock changes go through
`_apply_movement`, which writes an append-only ledger row (the source of truth)
and updates the derived `stock` row in the SAME transaction. Reductions are
guarded so on-hand quantity can never go negative.

Stock/ledger operations other modules rely on:
    - get_stock / list_stock         (read current on-hand)
    - receive_stock / adjust_stock   (mutating; write ledger + stock atomically)
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.modules.catalog import service as catalog_service
from app.modules.inventory.constants import (
    MovementType,
    PicklistItemStatus,
    PicklistStatus,
)
from app.modules.inventory.events import PickingCompleted
from app.modules.inventory.models import (
    InventoryTransaction,
    Picklist,
    PicklistItem,
    Stock,
    Warehouse,
)
from app.shared.events import event_bus


class ConflictError(Exception):
    """Unique constraint violation (warehouse code taken)."""


class ValidationError(Exception):
    """A referenced warehouse/SKU doesn't exist or isn't active."""


class NotFoundError(Exception):
    pass


class InsufficientStock(Exception):
    """A reduction would take on-hand quantity below zero."""


# ---- warehouses ----


def get_warehouse(db: Session, warehouse_id: int) -> Warehouse | None:
    return db.get(Warehouse, warehouse_id)


def warehouse_exists(db: Session, warehouse_id: int) -> bool:
    wh = db.get(Warehouse, warehouse_id)
    return wh is not None and wh.is_active


def list_warehouses(db: Session) -> list[Warehouse]:
    return list(
        db.scalars(select(Warehouse).where(Warehouse.is_active).order_by(Warehouse.name)).all()
    )


def create_warehouse(db: Session, *, code: str, name: str, address: str | None) -> Warehouse:
    if db.scalar(select(Warehouse).where(Warehouse.code == code)):
        raise ConflictError(f"warehouse code '{code}' already exists")
    wh = Warehouse(code=code, name=name, address=address)
    db.add(wh)
    db.commit()
    db.refresh(wh)
    return wh


# ---- stock reads ----


def get_stock(db: Session, warehouse_id: int, sku_id: int) -> Stock | None:
    return db.scalar(
        select(Stock).where(Stock.warehouse_id == warehouse_id, Stock.sku_id == sku_id)
    )


def get_on_hand(db: Session, warehouse_id: int, sku_id: int) -> int:
    """Current on-hand quantity (0 if there's no stock row yet)."""
    stock = get_stock(db, warehouse_id, sku_id)
    return stock.quantity if stock is not None else 0


def list_stock(
    db: Session, *, warehouse_id: int | None = None, limit: int = 200, offset: int = 0
) -> list[Stock]:
    stmt = select(Stock).order_by(Stock.warehouse_id, Stock.sku_id).limit(limit).offset(offset)
    if warehouse_id is not None:
        stmt = stmt.where(Stock.warehouse_id == warehouse_id)
    return list(db.scalars(stmt).all())


def list_transactions(
    db: Session,
    *,
    warehouse_id: int | None = None,
    sku_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[InventoryTransaction]:
    stmt = (
        select(InventoryTransaction)
        .order_by(InventoryTransaction.transaction_id.desc())
        .limit(limit)
        .offset(offset)
    )
    if warehouse_id is not None:
        stmt = stmt.where(InventoryTransaction.warehouse_id == warehouse_id)
    if sku_id is not None:
        stmt = stmt.where(InventoryTransaction.sku_id == sku_id)
    return list(db.scalars(stmt).all())


# ---- stock mutation (internal core) ----


def _get_or_create_stock_locked(db: Session, warehouse_id: int, sku_id: int) -> Stock:
    """Fetch the (warehouse, sku) stock row with a row lock, creating it at
    quantity 0 if absent. The SELECT ... FOR UPDATE serialises concurrent
    mutations of the same row on Postgres; on SQLite writes serialise anyway.
    A savepoint handles the rare create-race (unique constraint)."""
    stmt = (
        select(Stock)
        .where(Stock.warehouse_id == warehouse_id, Stock.sku_id == sku_id)
        .with_for_update()
    )
    stock = db.execute(stmt).scalar_one_or_none()
    if stock is not None:
        return stock

    savepoint = db.begin_nested()
    try:
        stock = Stock(warehouse_id=warehouse_id, sku_id=sku_id, quantity=0, version=0)
        db.add(stock)
        db.flush()
        savepoint.commit()
        return stock
    except IntegrityError:
        savepoint.rollback()
        # another transaction created it first — re-fetch with the lock
        return db.execute(stmt).scalar_one()


def _apply_movement(
    db: Session,
    *,
    warehouse_id: int,
    sku_id: int,
    delta: int,
    movement_type: MovementType,
    created_by: int | None,
    reference_type: str | None = None,
    reference_id: int | None = None,
    notes: str | None = None,
    idempotency_key: str | None = None,
    commit: bool = True,
) -> InventoryTransaction:
    """Apply a signed stock delta: append one ledger row + update the derived
    stock row, atomically. Validates the warehouse and SKU. Returns the ledger
    transaction. Raises InsufficientStock if a reduction would go negative.

    commit=False lets a caller batch several movements (+ other changes) into
    one transaction and commit once — used by picklist completion."""
    if not warehouse_exists(db, warehouse_id):
        raise ValidationError(f"warehouse {warehouse_id} not found or inactive")
    if not catalog_service.sku_exists(db, sku_id):
        raise ValidationError(f"sku {sku_id} not found or inactive")
    if delta == 0:
        raise ValidationError("quantity change must be non-zero")

    # Idempotency: a repeated request with a seen key is a no-op returning the
    # original ledger row (guards double-submitted receipts).
    if idempotency_key is not None:
        existing = db.scalar(
            select(InventoryTransaction).where(
                InventoryTransaction.idempotency_key == idempotency_key
            )
        )
        if existing is not None:
            return existing

    stock = _get_or_create_stock_locked(db, warehouse_id, sku_id)
    new_quantity = stock.quantity + delta
    if new_quantity < 0:
        raise InsufficientStock(
            f"cannot reduce by {-delta}: only {stock.quantity} on hand "
            f"(warehouse {warehouse_id}, sku {sku_id})"
        )

    stock.quantity = new_quantity
    stock.version += 1

    txn = InventoryTransaction(
        warehouse_id=warehouse_id,
        sku_id=sku_id,
        movement_type=movement_type.value,
        quantity_delta=delta,
        quantity_after=new_quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        idempotency_key=idempotency_key,
        created_by=created_by,
        notes=notes,
    )
    db.add(txn)
    if commit:
        db.commit()
        db.refresh(txn)
    else:
        db.flush()
    return txn


# ---- stock mutation (public operations) ----


def receive_stock(
    db: Session,
    *,
    warehouse_id: int,
    sku_id: int,
    quantity: int,
    created_by: int | None,
    reference_type: str | None = None,
    reference_id: int | None = None,
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> InventoryTransaction:
    """Record incoming stock (e.g. a delivery from Ebco). Quantity must be > 0."""
    if quantity <= 0:
        raise ValidationError("receive quantity must be positive")
    return _apply_movement(
        db,
        warehouse_id=warehouse_id,
        sku_id=sku_id,
        delta=quantity,
        movement_type=MovementType.RECEIPT,
        created_by=created_by,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
        idempotency_key=idempotency_key,
    )


def adjust_stock(
    db: Session,
    *,
    warehouse_id: int,
    sku_id: int,
    delta: int,
    created_by: int | None,
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> InventoryTransaction:
    """Manual correction — signed delta (e.g. +5 found, -3 damaged). Cannot take
    on-hand below zero."""
    return _apply_movement(
        db,
        warehouse_id=warehouse_id,
        sku_id=sku_id,
        delta=delta,
        movement_type=MovementType.ADJUSTMENT,
        created_by=created_by,
        notes=notes,
        idempotency_key=idempotency_key,
    )


# ---- picklists (order fulfilment) ----


def get_picklist(db: Session, picklist_id: int) -> Picklist | None:
    return db.scalar(
        select(Picklist)
        .where(Picklist.picklist_id == picklist_id)
        .options(selectinload(Picklist.items))
    )


def get_picklist_for_order(db: Session, order_id: int) -> Picklist | None:
    return db.scalar(
        select(Picklist)
        .where(Picklist.order_id == order_id)
        .options(selectinload(Picklist.items))
    )


def list_picklists(
    db: Session, *, warehouse_id: int | None = None, status: str | None = None,
    limit: int = 100, offset: int = 0,
) -> list[Picklist]:
    stmt = (
        select(Picklist)
        .order_by(Picklist.picklist_id.desc())
        .options(selectinload(Picklist.items))
        .limit(limit)
        .offset(offset)
    )
    if warehouse_id is not None:
        stmt = stmt.where(Picklist.warehouse_id == warehouse_id)
    if status:
        stmt = stmt.where(Picklist.status == status)
    return list(db.scalars(stmt).all())


def generate_picklist(
    db: Session,
    *,
    order_id: int,
    warehouse_id: int,
    items: list[dict],
    notes: str | None = None,
    commit: bool = True,
) -> Picklist:
    """Create a picklist mirroring an order's line items. Idempotent per order:
    returns the existing picklist if one already exists. `items` is a list of
    {sku_id, quantity, sku_code?, product_name?}. Does NOT reserve stock (stock
    is checked/decremented at pick completion). commit=False lets the caller
    (order approval) create it inside the approval transaction."""
    existing = get_picklist_for_order(db, order_id)
    if existing is not None:
        return existing

    picklist = Picklist(
        order_id=order_id,
        warehouse_id=warehouse_id,
        status=PicklistStatus.PENDING.value,
        notes=notes,
    )
    db.add(picklist)
    db.flush()  # assign picklist_id
    for it in items:
        db.add(
            PicklistItem(
                picklist_id=picklist.picklist_id,
                sku_id=it["sku_id"],
                sku_code=it.get("sku_code"),
                product_name=it.get("product_name"),
                quantity_to_pick=it["quantity"],
                quantity_picked=0,
                status=PicklistItemStatus.PENDING.value,
            )
        )
    if commit:
        db.commit()
        db.refresh(picklist)
    else:
        db.flush()
    return picklist


def complete_picklist(
    db: Session,
    *,
    picklist_id: int,
    picks: list[dict],
    picked_by: int | None,
) -> Picklist:
    """Confirm picking: draw down stock for each picked item (append-only PICK
    ledger rows), mark the picklist completed, and sync the order's fulfilment
    (quantities + status) — all in ONE transaction.

    `picks` is a list of {picklist_item_id, quantity_picked}; any item omitted
    defaults to its full quantity_to_pick. Raises InsufficientStock (→409) if a
    pick exceeds on-hand. Order status is updated to fulfilled (all picked in
    full) or partially_fulfilled (any short) via order.service."""
    picklist = get_picklist(db, picklist_id)
    if picklist is None:
        raise NotFoundError(f"picklist {picklist_id} not found")
    if picklist.status == PicklistStatus.COMPLETED.value:
        raise ValidationError("picklist already completed")

    picks_by_item = {p["picklist_item_id"]: int(p["quantity_picked"]) for p in picks}
    picked_by_sku: dict[int, int] = {}

    for item in picklist.items:
        qty = picks_by_item.get(item.picklist_item_id, item.quantity_to_pick)
        qty = max(0, qty)
        if qty > 0:
            _apply_movement(
                db,
                warehouse_id=picklist.warehouse_id,
                sku_id=item.sku_id,
                delta=-qty,
                movement_type=MovementType.PICK,
                created_by=picked_by,
                reference_type="picklist",
                reference_id=picklist.picklist_id,
                commit=False,
            )
        item.quantity_picked = qty
        item.status = (
            PicklistItemStatus.PICKED.value
            if qty >= item.quantity_to_pick
            else PicklistItemStatus.SHORT.value
        )
        picked_by_sku[item.sku_id] = picked_by_sku.get(item.sku_id, 0) + qty

    picklist.status = PicklistStatus.COMPLETED.value
    picklist.completed_at = datetime.now(UTC)

    # Sync the order's fulfilment (order owns its tables). Lazy import avoids a
    # module-load cycle (order.service imports inventory.service at top).
    from app.modules.order import service as order_service

    order_service.apply_fulfillment(
        db, picklist.order_id, picked_by_sku, changed_by=picked_by, commit=False
    )

    db.commit()
    db.refresh(picklist)

    event_bus.publish(
        PickingCompleted(
            picklist_id=picklist.picklist_id,
            order_id=picklist.order_id,
            warehouse_id=picklist.warehouse_id,
        )
    )
    return picklist
