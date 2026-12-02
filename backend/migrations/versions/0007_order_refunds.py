"""Track cumulative order refunds.

Revision ID: 0007_order_refunds
Revises: 0006_referrals
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_order_refunds"
down_revision = "0006_referrals"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "orders",
        sa.Column("refunded_amount", sa.BigInteger(), server_default="0", nullable=False),
    )


def downgrade():
    op.drop_column("orders", "refunded_amount")
