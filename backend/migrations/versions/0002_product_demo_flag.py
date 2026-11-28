"""Mark demonstration products.

Revision ID: 0002_product_demo_flag
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_product_demo_flag"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "products",
        sa.Column("is_demo", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade():
    op.drop_column("products", "is_demo")
