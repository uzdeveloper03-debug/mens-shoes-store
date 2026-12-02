from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Integer, String, Text, ForeignKey, UniqueConstraint, false, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.database import Base

json_type = JSON().with_variant(JSONB, "postgresql")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[int] = mapped_column(BigInteger, nullable=False)
    image_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    colors: Mapped[list[str]] = mapped_column(json_type, nullable=False)
    sizes: Mapped[list[int]] = mapped_column(json_type, nullable=False)
    is_visible: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class StoreOrder(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    city: Mapped[str] = mapped_column(String(40), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    items: Mapped[list[dict]] = mapped_column(json_type, nullable=False)
    total_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_amount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)
    bonus_used: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)
    refunded_amount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)
    payment_status: Mapped[str] = mapped_column(
        String(24), default="pending", server_default="pending", nullable=False
    )
    tolovgo_order_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    tolovgo_pay_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    tolovgo_payment_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default="new", server_default="new", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class AdminAccount(Base):
    __tablename__ = "admin_accounts"
    __table_args__ = (
        CheckConstraint("slot IN (1, 2)", name="ck_admin_slot"),
        CheckConstraint("telegram_id > 0", name="ck_admin_telegram_id_positive"),
    )

    slot: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)


class RegisteredUser(Base):
    __tablename__ = "registered_users"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    first_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    username: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class StoreSetting(Base):
    __tablename__ = "store_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class ReferralProfile(Base):
    __tablename__ = "referral_profiles"
    telegram_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("registered_users.telegram_id", ondelete="CASCADE"), primary_key=True)
    referral_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    referred_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("registered_users.telegram_id"), nullable=True, index=True)
    discount_used: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    bonus_balance: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)


class ReferralReward(Base):
    __tablename__ = "referral_rewards"
    __table_args__ = (UniqueConstraint("order_id", name="uq_referral_reward_order"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    referrer_telegram_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("registered_users.telegram_id"), nullable=False, index=True)
    referred_telegram_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reward_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reversed_amount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)


class BonusTransaction(Base):
    __tablename__ = "bonus_transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("registered_users.telegram_id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str] = mapped_column(String(240), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
