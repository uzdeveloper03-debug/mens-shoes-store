"""Store TolovGo payment references on orders.

Revision ID: 0004_tolovgo_payment_fields
Revises: 0003_product_categories
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_tolovgo_payment_fields"
down_revision = "0003_product_categories"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("orders", sa.Column("tolovgo_order_id", sa.BigInteger(), nullable=True))
    op.add_column("orders", sa.Column("tolovgo_pay_url", sa.String(length=1000), nullable=True))
    op.add_column("orders", sa.Column("tolovgo_payment_created_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_orders_tolovgo_order_id",
        "orders",
        ["tolovgo_order_id"],
        unique=True,
    )


def downgrade():
    op.drop_index("ix_orders_tolovgo_order_id", table_name="orders")
    op.drop_column("orders", "tolovgo_payment_created_at")
    op.drop_column("orders", "tolovgo_pay_url")
    op.drop_column("orders", "tolovgo_order_id")
