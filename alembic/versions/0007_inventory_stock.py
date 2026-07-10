"""inventory: stock + inventory_transactions (append-only ledger)

Revision ID: 0007_inventory_stock
Revises: 0006_inventory_warehouses
Create Date: 2026-07-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0007_inventory_stock"
down_revision: Union[str, None] = "0006_inventory_warehouses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "stock",
        sa.Column("stock_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),  # → warehouses (no FK)
        sa.Column("sku_id", sa.BigInteger(), nullable=False),        # → catalog.skus (no FK)
        sa.Column("quantity", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("warehouse_id", "sku_id", name="uq_stock_warehouse_sku"),
    )

    op.create_table(
        "inventory_transactions",
        sa.Column("transaction_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("movement_type", sa.String(20), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),   # signed
        sa.Column("quantity_after", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(20)),
        sa.Column("reference_id", sa.BigInteger()),
        sa.Column("idempotency_key", sa.String(100)),
        sa.Column("created_by", sa.BigInteger()),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("idempotency_key", name="uq_inventory_transactions_idempotency_key"),
    )
    op.create_index(
        "ix_inventory_transactions_wh_sku", "inventory_transactions", ["warehouse_id", "sku_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_inventory_transactions_wh_sku", table_name="inventory_transactions")
    op.drop_table("inventory_transactions")
    op.drop_table("stock")
