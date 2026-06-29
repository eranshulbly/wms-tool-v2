"""catalog schema: categories, skus, sku_images

Revision ID: 0005_catalog
Revises: 0004_allocation
Create Date: 2026-06-29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_catalog"
down_revision: Union[str, None] = "0004_allocation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("category_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("parent_id", sa.BigInteger()),
        sa.Column("description", sa.String(255)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["parent_id"], ["categories.category_id"], ondelete="SET NULL"),
        sa.UniqueConstraint("name", name="uq_categories_name"),
    )
    op.create_index("ix_categories_parent_id", "categories", ["parent_id"])

    op.create_table(
        "skus",
        sa.Column("sku_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("sku_code", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("nickname", sa.String(200)),
        sa.Column("category_id", sa.BigInteger()),
        sa.Column("uom", sa.String(20)),
        sa.Column("size", sa.String(100)),
        sa.Column("weight", sa.Numeric(10, 3)),
        sa.Column("barcode", sa.String(100)),
        sa.Column("hsn_code", sa.String(20)),
        sa.Column("price", sa.Numeric(12, 2)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["category_id"], ["categories.category_id"], ondelete="SET NULL"),
        sa.UniqueConstraint("sku_code", name="uq_skus_sku_code"),
        sa.UniqueConstraint("barcode", name="uq_skus_barcode"),
    )
    op.create_index("ix_skus_name", "skus", ["name"])
    op.create_index("ix_skus_category_id", "skus", ["category_id"])

    op.create_table(
        "sku_images",
        sa.Column("image_id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("alt_text", sa.String(255)),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["sku_id"], ["skus.sku_id"], ondelete="CASCADE"),
    )
    op.create_index("ix_sku_images_sku_id", "sku_images", ["sku_id"])


def downgrade() -> None:
    op.drop_index("ix_sku_images_sku_id", table_name="sku_images")
    op.drop_table("sku_images")
    op.drop_index("ix_skus_category_id", table_name="skus")
    op.drop_index("ix_skus_name", table_name="skus")
    op.drop_table("skus")
    op.drop_index("ix_categories_parent_id", table_name="categories")
    op.drop_table("categories")
