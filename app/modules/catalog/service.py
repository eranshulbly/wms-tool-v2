"""Public business logic for the catalog module.

Other modules call these functions to resolve SKU details (order line items,
inventory stock keyed by SKU, ...). Keep models/schemas private to this module.
"""

from sqlalchemy.orm import Session

from app.modules.catalog.models import Sku


def get_sku(db: Session, sku_id: int) -> Sku | None:
    return db.get(Sku, sku_id)


def sku_exists(db: Session, sku_id: int) -> bool:
    sku = db.get(Sku, sku_id)
    return sku is not None and sku.is_active
