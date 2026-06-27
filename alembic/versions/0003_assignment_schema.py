"""assignment schema: jobs, job_status_history, worker_availability

Revision ID: 0003_assignment
Revises: 0002_order
Create Date: 2026-06-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_assignment"
down_revision: Union[str, None] = "0002_order"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("job_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("job_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("source_id", sa.BigInteger()),                    # id in source module (no FK)
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("assigned_to", sa.BigInteger()),                  # worker user_id (no FK)
        sa.Column("assigned_by", sa.BigInteger()),                  # null = auto-assigned
        sa.Column("assigned_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_jobs_queue", "jobs", ["status", "job_type", "warehouse_id"])
    op.create_index("ix_jobs_assigned_to", "jobs", ["assigned_to"])
    op.create_index("ix_jobs_source", "jobs", ["source_type", "source_id"])

    op.create_table(
        "job_status_history",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.BigInteger(), nullable=False),
        sa.Column("from_status", sa.String(20)),
        sa.Column("to_status", sa.String(20), nullable=False),
        sa.Column("changed_by", sa.BigInteger()),                   # null = system
        sa.Column("note", sa.String(255)),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.job_id"], ondelete="CASCADE"),
    )
    op.create_index("ix_job_status_history_job_id", "job_status_history", ["job_id"])

    op.create_table(
        "worker_availability",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),      # → user_auth.users (no FK)
        sa.Column("warehouse_id", sa.BigInteger()),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'offline'")),
        sa.Column("active_job_id", sa.BigInteger()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", name="uq_worker_availability_user"),
    )
    op.create_index(
        "ix_worker_availability_wh_status", "worker_availability", ["warehouse_id", "status"]
    )


def downgrade() -> None:
    op.drop_index("ix_worker_availability_wh_status", table_name="worker_availability")
    op.drop_table("worker_availability")
    op.drop_index("ix_job_status_history_job_id", table_name="job_status_history")
    op.drop_table("job_status_history")
    op.drop_index("ix_jobs_source", table_name="jobs")
    op.drop_index("ix_jobs_assigned_to", table_name="jobs")
    op.drop_index("ix_jobs_queue", table_name="jobs")
    op.drop_table("jobs")
