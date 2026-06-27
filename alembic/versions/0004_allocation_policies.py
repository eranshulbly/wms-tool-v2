"""assignment: allocation_policies (workforce ratio / time-of-day mix)

Revision ID: 0004_allocation
Revises: 0003_assignment
Create Date: 2026-06-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_allocation"
down_revision: Union[str, None] = "0003_assignment"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "allocation_policies",
        sa.Column("policy_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("job_type", sa.String(20), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("start_time", sa.Time()),                       # null = all day
        sa.Column("end_time", sa.Time()),
        sa.Column("days_of_week", sa.String(20)),                 # e.g. "1,2,3,4,5"; null = all days
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_allocation_policies_wh", "allocation_policies", ["warehouse_id", "is_active"])


def downgrade() -> None:
    op.drop_index("ix_allocation_policies_wh", table_name="allocation_policies")
    op.drop_table("allocation_policies")
