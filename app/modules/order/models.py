"""SQLAlchemy models owned by the order module.

Tables: orders, order_lines, order_status_history, ...

Rule: no foreign keys pointing OUT of this module. dealer_id (user_auth) and
sku_id (catalog) are plain ID columns validated in the service layer.
"""

from app.core.database import Base  # noqa: F401  -- import Base to define models below

# Define ORM models here as features are built, e.g.:
#
# class Order(Base):
#     __tablename__ = "orders"
#     ...
