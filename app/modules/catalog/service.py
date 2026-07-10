"""Public business logic for the catalog module.

Other modules call these functions to resolve SKU details (order line items,
inventory stock keyed by SKU, ...). Keep models/schemas private to this module.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalog.models import Category, Sku


class ConflictError(Exception):
    """Unique constraint violation (sku_code / barcode / category name taken)."""


class NotFoundError(Exception):
    pass


class ValidationError(Exception):
    """A referenced row (e.g. category_id) doesn't exist."""


# ---- SKU lookups (used by the order module) ----


def get_sku(db: Session, sku_id: int) -> Sku | None:
    return db.get(Sku, sku_id)


def sku_exists(db: Session, sku_id: int) -> bool:
    sku = db.get(Sku, sku_id)
    return sku is not None and sku.is_active


# ---- SKU management ----


def list_skus(
    db: Session, *, active_only: bool = False, limit: int = 100, offset: int = 0
) -> list[Sku]:
    stmt = select(Sku).order_by(Sku.name).limit(limit).offset(offset)
    if active_only:
        stmt = stmt.where(Sku.is_active)
    return list(db.scalars(stmt).all())


def create_sku(
    db: Session,
    *,
    sku_code: str,
    name: str,
    description: str | None = None,
    nickname: str | None = None,
    category_id: int | None = None,
    uom: str | None = None,
    size: str | None = None,
    weight: float | None = None,
    barcode: str | None = None,
    hsn_code: str | None = None,
    price: float | None = None,
) -> Sku:
    if db.scalar(select(Sku).where(Sku.sku_code == sku_code)):
        raise ConflictError(f"sku_code '{sku_code}' already exists")
    if barcode and db.scalar(select(Sku).where(Sku.barcode == barcode)):
        raise ConflictError(f"barcode '{barcode}' already exists")
    if category_id is not None and db.get(Category, category_id) is None:
        raise ValidationError(f"category {category_id} not found")

    sku = Sku(
        sku_code=sku_code,
        name=name,
        description=description,
        nickname=nickname,
        category_id=category_id,
        uom=uom,
        size=size,
        weight=weight,
        barcode=barcode,
        hsn_code=hsn_code,
        price=price,
    )
    db.add(sku)
    db.commit()
    db.refresh(sku)
    return sku


def update_sku(db: Session, sku_id: int, changes: dict) -> Sku:
    """Applies only the provided (non-None) fields. sku_code is immutable and
    is never updatable here (other modules snapshot it at order time)."""
    sku = db.get(Sku, sku_id)
    if sku is None:
        raise NotFoundError(f"sku {sku_id} not found")

    new_barcode = changes.get("barcode")
    if new_barcode and new_barcode != sku.barcode:
        if db.scalar(select(Sku).where(Sku.barcode == new_barcode)):
            raise ConflictError(f"barcode '{new_barcode}' already exists")

    new_category_id = changes.get("category_id")
    if new_category_id is not None and db.get(Category, new_category_id) is None:
        raise ValidationError(f"category {new_category_id} not found")

    for field, value in changes.items():
        if value is not None:
            setattr(sku, field, value)
    db.commit()
    db.refresh(sku)
    return sku


# ---- Category management ----


def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)).all())


def create_category(
    db: Session, *, name: str, parent_id: int | None = None, description: str | None = None
) -> Category:
    if db.scalar(select(Category).where(Category.name == name)):
        raise ConflictError(f"category '{name}' already exists")
    if parent_id is not None and db.get(Category, parent_id) is None:
        raise ValidationError(f"parent category {parent_id} not found")
    category = Category(name=name, parent_id=parent_id, description=description)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category
