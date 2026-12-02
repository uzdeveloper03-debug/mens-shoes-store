"""Add referral profiles, rewards and bonus ledger.

Revision ID: 0006_referrals
Revises: 0005_users_and_settings
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_referrals"
down_revision = "0005_users_and_settings"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("orders", sa.Column("discount_amount", sa.BigInteger(), server_default="0", nullable=False))
    op.add_column("orders", sa.Column("bonus_used", sa.BigInteger(), server_default="0", nullable=False))
    op.create_table(
        "referral_profiles",
        sa.Column("telegram_id", sa.BigInteger(), sa.ForeignKey("registered_users.telegram_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("referral_code", sa.String(32), nullable=False, unique=True),
        sa.Column("referred_by", sa.BigInteger(), sa.ForeignKey("registered_users.telegram_id"), nullable=True),
        sa.Column("discount_used", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("bonus_balance", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.create_index("ix_referral_profiles_referred_by", "referral_profiles", ["referred_by"])
    op.create_table(
        "referral_rewards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.BigInteger(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("referrer_telegram_id", sa.BigInteger(), sa.ForeignKey("registered_users.telegram_id"), nullable=False),
        sa.Column("referred_telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("reward_amount", sa.BigInteger(), nullable=False),
        sa.Column("reversed_amount", sa.BigInteger(), server_default="0", nullable=False),
        sa.UniqueConstraint("order_id", name="uq_referral_reward_order"),
    )
    op.create_index("ix_referral_rewards_referrer_telegram_id", "referral_rewards", ["referrer_telegram_id"])
    op.create_table(
        "bonus_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("telegram_id", sa.BigInteger(), sa.ForeignKey("registered_users.telegram_id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.BigInteger(), sa.ForeignKey("orders.id", ondelete="SET NULL"), nullable=True),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("note", sa.String(240), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_bonus_transactions_telegram_id", "bonus_transactions", ["telegram_id"])


def downgrade():
    op.drop_index("ix_bonus_transactions_telegram_id", table_name="bonus_transactions")
    op.drop_table("bonus_transactions")
    op.drop_index("ix_referral_rewards_referrer_telegram_id", table_name="referral_rewards")
    op.drop_table("referral_rewards")
    op.drop_index("ix_referral_profiles_referred_by", table_name="referral_profiles")
    op.drop_table("referral_profiles")
    op.drop_column("orders", "bonus_used")
    op.drop_column("orders", "discount_amount")
