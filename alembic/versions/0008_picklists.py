"""inventory: picklists + picklist_items

Revision ID: 0008_picklists
Revises: 0007_inventory_stock
Create Date: 2026-07-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0008_picklists"
down_revision: Union[str, None] = "0007_inventory_stock"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "picklists",
        sa.Column("picklist_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.BigInteger(), nullable=False),      # → order.orders (no FK)
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("notes", sa.Text()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_picklists_order_id", "picklists", ["order_id"])

    op.create_table(
        "picklist_items",
        sa.Column("picklist_item_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("picklist_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),        # → catalog.skus (no FK)
        sa.Column("sku_code", sa.String(100)),
        sa.Column("product_name", sa.String(255)),
        sa.Column("quantity_to_pick", sa.Integer(), nullable=False),
        sa.Column("quantity_picked", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'pending'")),
        sa.ForeignKeyConstraint(["picklist_id"], ["picklists.picklist_id"], ondelete="CASCADE"),
    )
    op.create_index("ix_picklist_items_picklist_id", "picklist_items", ["picklist_id"])


def downgrade() -> None:
    op.drop_index("ix_picklist_items_picklist_id", table_name="picklist_items")
    op.drop_table("picklist_items")
    op.drop_index("ix_picklists_order_id", table_name="picklists")
    op.drop_table("picklists")
