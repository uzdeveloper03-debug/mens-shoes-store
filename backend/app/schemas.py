from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

City = Literal["Ташкент", "Коканд"]
Category = Literal["Классика", "Спортивная", "Повседневная"]
OrderStatus = Literal["new", "confirmed", "shipped", "cancelled"]


class ProductBase(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=3000)
    price: int = Field(gt=0, le=1_000_000_000)
    image_url: str = Field(min_length=1, max_length=1000)
    category: Category
    colors: list[str] = Field(min_length=1, max_length=20)
    sizes: list[int] = Field(min_length=1, max_length=30)
    is_visible: bool = True
    is_demo: bool = False

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str) -> str:
        if value.startswith(("/uploads/", "/api/media/")):
            return value
        if not value.startswith(("https://", "http://")):
            raise ValueError("Укажите URL изображения или загрузите файл")
        return value

    @field_validator("colors")
    @classmethod
    def validate_colors(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if not cleaned or any(not value or len(value) > 40 for value in cleaned):
            raise ValueError("Цвет должен содержать от 1 до 40 символов")
        return list(dict.fromkeys(cleaned))

    @field_validator("sizes")
    @classmethod
    def validate_sizes(cls, values: list[int]) -> list[int]:
        if any(size < 20 or size > 55 for size in values):
            raise ValueError("Размер обуви должен быть от 20 до 55")
        cleaned = sorted(set(values))
        if not cleaned:
            raise ValueError("Добавьте хотя бы один размер обуви")
        return cleaned


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, min_length=1, max_length=3000)
    price: int | None = Field(default=None, gt=0, le=1_000_000_000)
    image_url: str | None = Field(default=None, min_length=1, max_length=1000)
    category: Category | None = None
    colors: list[str] | None = Field(default=None, min_length=1, max_length=20)
    sizes: list[int] | None = Field(default=None, min_length=1, max_length=30)
    is_visible: bool | None = None
    is_demo: bool | None = None


class ProductRead(ProductBase):
    id: int
    category: str
    model_config = ConfigDict(from_attributes=True)


class OrderItemInput(BaseModel):
    product_id: int = Field(gt=0)
    size: int = Field(ge=20, le=55)
    color: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=1, le=20)


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=32)
    city: City
    address: str = Field(min_length=3, max_length=300)
    items: list[OrderItemInput] = Field(min_length=1, max_length=30)
    bonus_to_use: int = Field(default=0, ge=0, le=1_000_000_000)

    @field_validator("customer_name", "phone", "address")
    @classmethod
    def strip_required_text(cls, value: str, info: ValidationInfo) -> str:
        cleaned = value.strip()
        minimum = {"customer_name": 1, "phone": 7, "address": 3}[info.field_name]
        if len(cleaned) < minimum:
            raise ValueError(f"Минимальная длина поля: {minimum}")
        return cleaned


class OrderItemRead(BaseModel):
    product_id: int
    name: str
    price: int
    size: int
    color: str
    quantity: int
    is_demo: bool = False


class OrderRead(BaseModel):
    id: int
    customer_name: str
    phone: str
    city: str
    address: str
    items: list[OrderItemRead]
    total_amount: int
    discount_amount: int = 0
    bonus_used: int = 0
    refunded_amount: int = 0
    payment_status: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderRefundCreate(BaseModel):
    amount: int = Field(gt=0, le=1_000_000_000)


class BonusAdjustmentCreate(BaseModel):
    telegram_id: int = Field(gt=0)
    amount: int = Field(gt=0, le=1_000_000_000)
    action: Literal["credit", "debit"]
    note: str = Field(min_length=3, max_length=240)


class AdministratorCreate(BaseModel):
    telegram_id: int = Field(gt=0)


class AdministratorRead(BaseModel):
    telegram_id: int
    slot: int
    model_config = ConfigDict(from_attributes=True)


class SessionRead(BaseModel):
    telegram_id: int
    is_admin: bool
    is_owner: bool
    telegram_name: str | None = None
    username: str | None = None


class AdminStatsRead(BaseModel):
    total_orders: int
    new_orders: int
    total_revenue: int
    total_products: int
    total_users: int


class ReferralProfileRead(BaseModel):
    referral_code: str
    referral_link: str
    bonus_balance: int
    invited_count: int
    successful_orders: int
    total_earned: int
    first_purchase_discount_eligible: bool = False
    transactions: list[dict]
