"""Public business logic for the inventory module.

This slice only exposes warehouse master-data operations (needed to validate
order.warehouse_id and user_warehouse_access.warehouse_id). Stock/ledger/
picklist operations are added when that part of the module is built.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.inventory.models import Warehouse


class ConflictError(Exception):
    """Unique constraint violation (warehouse code taken)."""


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
