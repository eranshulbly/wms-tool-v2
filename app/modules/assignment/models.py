"""SQLAlchemy models owned by the assignment module.

Tables: jobs, job_status_history, worker_availability

`jobs` is the single work queue for the whole warehouse. Jobs are created
reactively from events other modules emit (transfer-in → stacking, picklist
generated → picking, picking done → packing, ...) and dispatched to free,
eligible workers.

Boundary rule: FKs only point within this module. worker user ids
(assigned_to / user_id), warehouse_id, and source_id (picklist/order/transfer in
other modules) are plain ID columns, validated in the service layer.
"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.assignment.constants import AvailabilityStatus, JobStatus


class Job(Base):
    __tablename__ = "jobs"

    job_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    job_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=JobStatus.PENDING.value,
        server_default=sa.text("'pending'"),
    )
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_id: Mapped[int | None] = mapped_column(BigInteger)  # id in the source module (no FK)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=sa.text("0"))
    assigned_to: Mapped[int | None] = mapped_column(BigInteger)   # worker user_id (no FK)
    assigned_by: Mapped[int | None] = mapped_column(BigInteger)   # null = auto-assigned
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    status_history: Mapped[list["JobStatusHistory"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # Queue lookup: "next pending <job_type> in <warehouse>"
        Index("ix_jobs_queue", "status", "job_type", "warehouse_id"),
        Index("ix_jobs_assigned_to", "assigned_to"),
        Index("ix_jobs_source", "source_type", "source_id"),
    )


class JobStatusHistory(Base):
    __tablename__ = "job_status_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("jobs.job_id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by: Mapped[int | None] = mapped_column(BigInteger)  # user_id, null = system
    note: Mapped[str | None] = mapped_column(String(255))
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job: Mapped["Job"] = relationship(back_populates="status_history")


class WorkerAvailability(Base):
    """Live presence/capacity for a worker — one row per user.

    The auto-assignment engine reads this to find free workers; eligibility
    (which job_types they may do) comes from RBAC in user_auth.
    """

    __tablename__ = "worker_availability"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)  # → user_auth.users (no FK)
    warehouse_id: Mapped[int | None] = mapped_column(BigInteger)      # current warehouse
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=AvailabilityStatus.OFFLINE.value,
        server_default=sa.text("'offline'"),
    )
    active_job_id: Mapped[int | None] = mapped_column(BigInteger)     # job currently in progress
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("user_id", name="uq_worker_availability_user"),
        Index("ix_worker_availability_wh_status", "warehouse_id", "status"),
    )
