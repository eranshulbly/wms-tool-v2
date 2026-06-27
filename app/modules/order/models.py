"""SQLAlchemy models owned by the order module.

Tables: orders, order_items, order_status_history

The order captures the dealer's DEMAND (what a sales rep noted down). It is not
linked to inventory: after a manager approves it, the inventory module generates
a picklist from real stock — that picklist lives in inventory, may differ from
the order, and is coordinated via events (OrderApproved → ... → fulfillment
outcomes synced back onto order_items).

Boundary rule: FKs only point within this module. dealer_id (user_auth.dealers),
created_by/approved_by (user_auth.users), warehouse_id (other module) and sku_id
(catalog.skus) are plain ID columns, validated in the service layer.
"""

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.order.constants import OrderItemStatus, OrderStatus


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    dealer_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)  # sales rep
    warehouse_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # target warehouse
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=OrderStatus.SUBMITTED.value,
        server_default=sa.text("'submitted'"), index=True,
    )
    approved_by: Mapped[int | None] = mapped_column(BigInteger)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected_delivery_date: Mapped[date | None] = mapped_column(Date)
    total_amount: Mapped[float | None] = mapped_column(Numeric(12, 2))  # reserved; not populated yet
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["OrderStatusHistory"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    order_item_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("orders.order_id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[int] = mapped_column(BigInteger, nullable=False)  # → catalog.skus (no FK)
    sku_code: Mapped[str | None] = mapped_column(String(100))       # snapshot at order time
    product_name: Mapped[str | None] = mapped_column(String(255))   # snapshot at order time
    uom: Mapped[str | None] = mapped_column(String(20))
    quantity_requested: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_fulfilled: Mapped[int | None] = mapped_column(Integer)  # synced from inventory picklist
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2))  # reserved; not populated yet
    line_total: Mapped[float | None] = mapped_column(Numeric(12, 2))  # reserved; not populated yet
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=OrderItemStatus.PENDING.value,
        server_default=sa.text("'pending'"),
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    order: Mapped["Order"] = relationship(back_populates="items")


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("orders.order_id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by: Mapped[int | None] = mapped_column(BigInteger)  # user_id, null = system
    note: Mapped[str | None] = mapped_column(String(255))
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    order: Mapped["Order"] = relationship(back_populates="status_history")
