"""SQLAlchemy models owned by the catalog module.

Tables: skus, categories, sku_images

A SKU is a product the warehouse stocks/ships (flat model — each SKU is a
sellable item; no product/variant split). Other modules reference a SKU by
plain `sku_id` (order_items snapshot sku_code/name/uom at order time).

Boundary rule: FKs only point within this module (sku→category, image→sku,
category→category). Stock levels are NOT here — they live in the inventory module.
"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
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


class Category(Base):
    __tablename__ = "categories"

    category_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    parent_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("categories.category_id", ondelete="SET NULL"), index=True
    )
    description: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Sku(Base):
    __tablename__ = "skus"

    sku_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sku_code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    nickname: Mapped[str | None] = mapped_column(String(200))
    category_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("categories.category_id", ondelete="SET NULL"), index=True
    )
    uom: Mapped[str | None] = mapped_column(String(20))          # unit of measure: pcs, box, kg…
    size: Mapped[str | None] = mapped_column(String(100))        # free-form, e.g. "M" or "10x20x5cm"
    weight: Mapped[float | None] = mapped_column(Numeric(10, 3))  # kg
    barcode: Mapped[str | None] = mapped_column(String(100), unique=True)  # nullable; for scanning
    hsn_code: Mapped[str | None] = mapped_column(String(20))     # tax classification (GST)
    price: Mapped[float | None] = mapped_column(Numeric(12, 2))  # MRP / reference price
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    images: Mapped[list["SkuImage"]] = relationship(
        back_populates="sku", cascade="all, delete-orphan"
    )


class SkuImage(Base):
    __tablename__ = "sku_images"

    image_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sku_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("skus.sku_id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)  # S3 object URL/key
    alt_text: Mapped[str | None] = mapped_column(String(255))
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=sa.text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    sku: Mapped["Sku"] = relationship(back_populates="images")
