"""SQLAlchemy models owned by the assignment module.

Tables: assignments, assignment_rules, worker_availability, ...

Rule: no foreign keys pointing OUT of this module. worker_id (user_auth),
task_id (inventory) and order_id (order) are plain ID columns.
"""

from app.core.database import Base  # noqa: F401  -- import Base to define models below

# Define ORM models here as features are built, e.g.:
#
# class Assignment(Base):
#     __tablename__ = "assignments"
#     ...
