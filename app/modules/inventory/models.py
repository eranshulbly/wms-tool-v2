"""SQLAlchemy models owned by the inventory module.

Tables: stock, inventory_transactions (append-only ledger), locations,
picklists, picklist_items (to be built)

Rule: no foreign keys pointing OUT of this module. sku_id (catalog), order_id
(order) and worker_id (user_auth) are plain ID columns validated in the service
layer.

Inventory correctness reminders for when models/queries are added:
    - Keep inventory_transactions append-only as the source of truth.
    - Mutate stock with atomic conditional UPDATEs (... WHERE qty >= :n) and
      check rowcount; or SELECT ... FOR UPDATE inside a transaction.
"""

from app.core.database import Base  # noqa: F401  -- import Base to define models below

# Define ORM models here as features are built, e.g.:
#
# class Stock(Base):
#     __tablename__ = "stock"
#     ...
