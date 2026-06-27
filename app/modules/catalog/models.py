"""SQLAlchemy models owned by the catalog module.

Tables: skus, sku_images, categories, ...

Rule: no foreign keys pointing OUT of this module. Reference other modules'
entities by ID only.
"""

from app.core.database import Base  # noqa: F401  -- import Base to define models below

# Define ORM models here as features are built, e.g.:
#
# class Sku(Base):
#     __tablename__ = "skus"
#     ...
