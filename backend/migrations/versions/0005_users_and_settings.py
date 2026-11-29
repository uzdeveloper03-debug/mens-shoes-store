"""Track bot users and store welcome settings.

Revision ID: 0005_users_and_settings
Revises: 0004_tolovgo_payment_fields
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_users_and_settings"
down_revision = "0004_tolovgo_payment_fields"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "registered_users",
        sa.Column("telegram_id", sa.BigInteger(), primary_key=True),
        sa.Column("first_name", sa.String(length=160), nullable=True),
        sa.Column("username", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "store_settings",
        sa.Column("key", sa.String(length=80), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
    )


def downgrade():
    op.drop_table("store_settings")
    op.drop_table("registered_users")
