"""SQLAlchemy models owned by the user_auth module.

Tables: users, dealers, roles, ...

Rule: no foreign keys that point OUT of this module. Reference entities owned by
other modules (orders, SKUs, ...) by plain ID columns and validate in the
service layer, so this module stays independently extractable.
"""

from app.core.database import Base  # noqa: F401  -- import Base to define models below

# Define ORM models here as features are built, e.g.:
#
# class User(Base):
#     __tablename__ = "users"
#     id: Mapped[int] = mapped_column(primary_key=True)
#     ...
