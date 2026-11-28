"""Use the store's canonical product categories.

Revision ID: 0003_canonical_product_categories
Revises: 0002_product_demo_flag
"""
from alembic import op

revision = "0003_canonical_product_categories"
down_revision = "0002_product_demo_flag"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "UPDATE products SET category = 'Спортивная' WHERE category = 'Кроссовки'"
    )
    op.execute(
        "UPDATE products SET category = 'Повседневная' WHERE category = 'Повседневные'"
    )


def downgrade():
    op.execute(
        "UPDATE products SET category = 'Кроссовки' WHERE category = 'Спортивная'"
    )
    op.execute(
        "UPDATE products SET category = 'Повседневные' WHERE category = 'Повседневная'"
    )
