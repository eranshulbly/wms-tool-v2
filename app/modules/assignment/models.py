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

from datetime import datetime, time

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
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


class AllocationPolicy(Base):
    """Workforce allocation policy: the desired mix of job types for a warehouse.

    Expresses both fixed ratios (e.g. picking 70 / stacking 30) and time-of-day
    preference (weights scoped to a time window). The auto-assignment engine reads
    the active rows for "now" and, for a free multi-skilled worker, assigns the
    job type most behind its target share (target = weight / sum of active
    weights), measuring the recent actual split from the `jobs` table.

    Examples (per warehouse):
      70/30 all day      → (picking, 70, null..null), (stacking, 30, null..null)
      time-of-day split  → (picking, 100, 09:00-13:00), (stacking, 100, 13:00-17:00)

    Does NOT change job eligibility — a worker must still hold the job_type's RBAC
    permission. This only biases WHICH eligible type a free worker is given.
    """

    __tablename__ = "allocation_policies"

    policy_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    warehouse_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    job_type: Mapped[str] = mapped_column(String(20), nullable=False)
    weight: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=sa.text("0"))
    start_time: Mapped[time | None] = mapped_column(Time)        # null = all day
    end_time: Mapped[time | None] = mapped_column(Time)
    days_of_week: Mapped[str | None] = mapped_column(String(20))  # e.g. "1,2,3,4,5"; null = all days
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (Index("ix_allocation_policies_wh", "warehouse_id", "is_active"),)
