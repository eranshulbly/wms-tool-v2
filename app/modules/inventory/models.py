"""SQLAlchemy models owned by the inventory module.

Tables: warehouses (minimal, this slice). stock, inventory_transactions
(append-only ledger), locations, picklists, picklist_items to be built later.

Boundary rule: no foreign keys pointing OUT of this module. sku_id (catalog),
order_id (order) and worker_id (user_auth) are plain ID columns validated in
the service layer.

Inventory correctness reminders for when stock/ledger models are added:
    - Keep inventory_transactions append-only as the source of truth.
    - Mutate stock with atomic conditional UPDATEs (... WHERE qty >= :n) and
      check rowcount; or SELECT ... FOR UPDATE inside a transaction.
"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import BigInteger, Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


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
