"""SQLAlchemy models owned by the inventory module.

Tables: warehouses, stock, inventory_transactions (append-only ledger).
locations, picklists, picklist_items to be built later.

Boundary rule: no foreign keys pointing OUT of this module. sku_id (catalog),
order_id (order) and worker_id (user_auth) are plain ID columns validated in
the service layer.

Stock correctness model (see inventory.service):
    - `inventory_transactions` is the append-only source of truth — every stock
      change is one immutable row (never updated/deleted).
    - `stock` is a derived, fast-read materialisation of current on-hand qty,
      updated in the SAME transaction as the ledger insert.
    - Reductions use an atomic conditional UPDATE (... WHERE quantity >= :n) and
      check rowcount, so stock can never go negative under concurrency.
"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.inventory.constants import PicklistItemStatus, PicklistStatus


class Warehouse(Base):
    __tablename__ = "warehouses"

    warehouse_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Stock(Base):
    """Current on-hand quantity of one SKU in one warehouse.

    Derived state: authoritative history lives in inventory_transactions. One
    row per (warehouse_id, sku_id). `version` supports optimistic-lock checks.
    """

    __tablename__ = "stock"

    stock_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, nullable=False)  # → inventory.warehouses
    sku_id: Mapped[int] = mapped_column(BigInteger, nullable=False)        # → catalog.skus (no FK)
    quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("warehouse_id", "sku_id", name="uq_stock_warehouse_sku"),
    )


class InventoryTransaction(Base):
    """Append-only ledger. One immutable row per stock movement — the source of
    truth from which `stock` is derived. Never updated or deleted.

    quantity_delta is signed: positive for receipts/returns/positive adjustments,
    negative for picks/negative adjustments.
    """

    __tablename__ = "inventory_transactions"

    transaction_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sku_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    movement_type: Mapped[str] = mapped_column(String(20), nullable=False)  # MovementType
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)     # signed
    quantity_after: Mapped[int] = mapped_column(Integer, nullable=False)     # on-hand after applying
    # Soft pointer to whatever caused this movement (order/picklist/PO); no FK.
    reference_type: Mapped[str | None] = mapped_column(String(20))
    reference_id: Mapped[int | None] = mapped_column(BigInteger)
    # Optional idempotency key — a repeated mutating request with the same key is
    # a no-op returning the original result (guards double-submitted receipts).
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger)  # user_id, null = system
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        sa.Index("ix_inventory_transactions_wh_sku", "warehouse_id", "sku_id"),
    )


class Picklist(Base):
    """The pick plan generated when an order is approved — what to pull, from
    where. One per order (this slice). order_id references order.orders (no FK)."""

    __tablename__ = "picklists"

    picklist_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)  # → order.orders
    warehouse_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PicklistStatus.PENDING.value,
        server_default=sa.text("'pending'"),
    )
    notes: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list["PicklistItem"]] = relationship(
        back_populates="picklist", cascade="all, delete-orphan"
    )


class PicklistItem(Base):
    __tablename__ = "picklist_items"

    picklist_item_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    picklist_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("picklists.picklist_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    sku_id: Mapped[int] = mapped_column(BigInteger, nullable=False)  # → catalog.skus (no FK)
    sku_code: Mapped[str | None] = mapped_column(String(100))        # snapshot
    product_name: Mapped[str | None] = mapped_column(String(255))    # snapshot
    quantity_to_pick: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_picked: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=sa.text("0")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PicklistItemStatus.PENDING.value,
        server_default=sa.text("'pending'"),
    )

    picklist: Mapped["Picklist"] = relationship(back_populates="items")
