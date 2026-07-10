"""Public business logic for the inventory module.

Warehouses (master data) + stock tracking. Stock changes go through
`_apply_movement`, which writes an append-only ledger row (the source of truth)
and updates the derived `stock` row in the SAME transaction. Reductions are
guarded so on-hand quantity can never go negative.

Stock/ledger operations other modules rely on:
    - get_stock / list_stock         (read current on-hand)
    - receive_stock / adjust_stock   (mutating; write ledger + stock atomically)
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.catalog import service as catalog_service
from app.modules.inventory.constants import MovementType
from app.modules.inventory.models import InventoryTransaction, Stock, Warehouse


class ConflictError(Exception):
    """Unique constraint violation (warehouse code taken)."""


class ValidationError(Exception):
    """A referenced warehouse/SKU doesn't exist or isn't active."""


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
) -> InventoryTransaction:
    """Apply a signed stock delta: append one ledger row + update the derived
    stock row, atomically. Validates the warehouse and SKU. Returns the ledger
    transaction. Raises InsufficientStock if a reduction would go negative."""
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
    db.commit()
    db.refresh(txn)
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
