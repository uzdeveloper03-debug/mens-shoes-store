import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.dependencies import require_admin, require_owner
from app.models import AdminAccount, BonusTransaction, Product, ReferralProfile, ReferralReward, RegisteredUser, StoreOrder, StoreSetting
from app.schemas import (
    AdminStatsRead,
    AdministratorCreate,
    AdministratorRead,
    OrderRead,
    OrderRefundCreate,
    OrderStatusUpdate,
    ProductCreate,
    ProductRead,
    ProductUpdate,
)
from app.security import TelegramUser

router = APIRouter(prefix="/admin")
MAX_IMAGE_SIZE = 8 * 1024 * 1024
IMAGE_TYPES = {
    "image/jpeg": (".jpg", lambda data: data.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": (".webp", lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP"),
}

@router.post("/uploads", status_code=status.HTTP_201_CREATED)
async def upload_product_image(
    image: UploadFile = File(...),
    _: TelegramUser = Depends(require_admin),
):
    image_type = IMAGE_TYPES.get(image.content_type or "")
    if image_type is None:
        raise HTTPException(status_code=415, detail="Поддерживаются только JPEG, PNG и WebP")

    content = await image.read(MAX_IMAGE_SIZE + 1)
    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=413, detail="Размер изображения не должен превышать 8 МБ")
    extension, validate_signature = image_type
    if not validate_signature(content):
        raise HTTPException(status_code=415, detail="Файл не является корректным изображением")

    if not settings.bot_token or not settings.telegram_media_chat_id:
        raise HTTPException(
            status_code=503,
            detail="Не настроен Telegram-канал для хранения фотографий. Добавьте TELEGRAM_MEDIA_CHAT_ID в Render.",
        )

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"https://api.telegram.org/bot{settings.bot_token}/sendDocument",
                data={"chat_id": settings.telegram_media_chat_id},
                files={"document": (f"product{extension}", content, image.content_type)},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="Telegram не смог сохранить фотографию. Проверьте канал и права бота.",
        ) from None

    document = payload.get("result", {}).get("document", {}) if isinstance(payload, dict) else {}
    file_id = document.get("file_id") if isinstance(document, dict) else None
    if payload.get("ok") is not True or not isinstance(file_id, str):
        raise HTTPException(status_code=502, detail="Telegram вернул некорректный ответ при сохранении фотографии")
    return {"image_url": f"/api/media/{file_id}"}

@router.get("/products", response_model=list[ProductRead])
def list_all_products(
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Product).order_by(Product.id)).all()


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = Product(**payload.model_dump(mode="json"))
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.patch("/products/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    fields = payload.model_dump(exclude_unset=True)
    if any(value is None for value in fields.values()):
        raise HTTPException(status_code=422, detail="Поля товара не могут иметь значение null")
    merged = ProductCreate.model_validate(
        {
            "name": product.name,
            "description": product.description,
            "price": product.price,
            "image_url": product.image_url,
            "category": product.category,
            "colors": product.colors,
            "sizes": product.sizes,
            "is_visible": product.is_visible,
            "is_demo": product.is_demo,
            **fields,
        }
    )
    for key, value in merged.model_dump(mode="json").items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/products/{product_id}", response_model=ProductRead)
def delete_product(
    product_id: int,
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    product.is_visible = False
    db.commit()
    db.refresh(product)
    return product


@router.get("/orders", response_model=list[OrderRead])
def list_orders(
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db.scalars(select(StoreOrder).order_by(StoreOrder.created_at.desc())).all()


@router.patch("/orders/{order_id}", response_model=OrderRead)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    order = db.get(StoreOrder, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if payload.status == "shipped" and order.payment_status != "paid":
        raise HTTPException(
            status_code=409,
            detail="Нельзя отправить заказ до подтверждения оплаты",
        )
    previous_status = order.status
    if payload.status == "cancelled" and previous_status != "cancelled":
        buyer = db.scalar(select(ReferralProfile).where(ReferralProfile.telegram_id == order.telegram_id).with_for_update())
        if buyer is not None and order.bonus_used:
            restored_total = db.scalar(select(func.coalesce(func.sum(BonusTransaction.amount), 0)).where(
                BonusTransaction.order_id == order.id,
                BonusTransaction.telegram_id == order.telegram_id,
                BonusTransaction.kind == "restored",
            )) or 0
            restore_delta = max(0, order.bonus_used - restored_total)
            if restore_delta:
                buyer.bonus_balance += restore_delta
                db.add(BonusTransaction(telegram_id=order.telegram_id, order_id=order.id, amount=restore_delta, kind="restored", note="Возврат бонусов за отменённый заказ"))
        if order.payment_status != "paid" and order.discount_amount and buyer is not None:
            other_paid_discount = db.scalar(select(StoreOrder.id).where(
                StoreOrder.telegram_id == order.telegram_id,
                StoreOrder.payment_status == "paid",
                StoreOrder.discount_amount > 0,
                StoreOrder.id != order.id,
            ).limit(1))
            if other_paid_discount is None:
                buyer.discount_used = False
        reward = db.scalar(select(ReferralReward).where(ReferralReward.order_id == order.id).with_for_update())
        if reward is not None:
            remaining_reward = max(0, reward.reward_amount - reward.reversed_amount)
            inviter = db.scalar(select(ReferralProfile).where(
                ReferralProfile.telegram_id == reward.referrer_telegram_id
            ).with_for_update())
            if inviter is not None and remaining_reward:
                amount_to_revoke = min(inviter.bonus_balance, remaining_reward)
                inviter.bonus_balance -= amount_to_revoke
                reward.reversed_amount += remaining_reward
                if amount_to_revoke:
                    db.add(BonusTransaction(
                        telegram_id=inviter.telegram_id, order_id=order.id,
                        amount=-amount_to_revoke, kind="revoked",
                        note=f"Списание бонуса за отменённый заказ №{order.id}",
                    ))
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/refund")
def record_order_refund(
    order_id: int,
    payload: OrderRefundCreate,
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Record a refund already issued by the payment provider or by the store."""
    order = db.scalar(select(StoreOrder).where(StoreOrder.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Возврат доступен только для оплаченного заказа")
    gross_amount = order.total_amount + order.bonus_used
    new_refunded = order.refunded_amount + payload.amount
    if new_refunded > gross_amount:
        raise HTTPException(status_code=400, detail="Сумма возвратов превышает сумму заказа")
    previous_refunded = order.refunded_amount
    order.refunded_amount = new_refunded

    # Restore the buyer's originally spent bonuses in proportion to the cumulative refund.
    buyer = db.scalar(select(ReferralProfile).where(
        ReferralProfile.telegram_id == order.telegram_id
    ).with_for_update())
    if buyer is not None and order.bonus_used and gross_amount:
        old_restore_target = order.bonus_used * previous_refunded // gross_amount
        new_restore_target = order.bonus_used * new_refunded // gross_amount
        restore_delta = new_restore_target - old_restore_target
        if restore_delta > 0:
            buyer.bonus_balance += restore_delta
            db.add(BonusTransaction(
                telegram_id=buyer.telegram_id, order_id=order.id,
                amount=restore_delta, kind="restored",
                note=f"Возврат бонусов за частичный возврат заказа №{order.id}",
            ))

    # Reverse the inviter reward proportionally; never create a negative balance.
    reward = db.scalar(select(ReferralReward).where(
        ReferralReward.order_id == order.id
    ).with_for_update())
    if reward is not None and gross_amount:
        target_reversed = reward.reward_amount * new_refunded // gross_amount
        reverse_delta = max(0, target_reversed - reward.reversed_amount)
        if reverse_delta:
            inviter = db.scalar(select(ReferralProfile).where(
                ReferralProfile.telegram_id == reward.referrer_telegram_id
            ).with_for_update())
            revoke = min(inviter.bonus_balance, reverse_delta) if inviter else 0
            if inviter is not None:
                inviter.bonus_balance -= revoke
            reward.reversed_amount += reverse_delta
            if revoke:
                db.add(BonusTransaction(
                    telegram_id=reward.referrer_telegram_id, order_id=order.id,
                    amount=-revoke, kind="revoked",
                    note=f"Перерасчёт бонуса после возврата заказа №{order.id}",
                ))

    if new_refunded == gross_amount:
        order.payment_status = "refunded"
    db.commit()
    return {
        "order_id": order.id,
        "refunded_amount": order.refunded_amount,
        "remaining_refundable": gross_amount - order.refunded_amount,
        "payment_status": order.payment_status,
    }


@router.get("/stats", response_model=AdminStatsRead)
def get_stats(
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total_orders = db.scalar(select(func.count(StoreOrder.id))) or 0
    new_orders = db.scalar(
        select(func.count(StoreOrder.id)).where(StoreOrder.status == "new")
    ) or 0
    paid_revenue = db.scalar(
        select(func.coalesce(func.sum(StoreOrder.total_amount), 0)).where(
            StoreOrder.payment_status == "paid"
        )
    ) or 0
    total_products = db.scalar(
        select(func.count(Product.id)).where(Product.is_visible.is_(True))
    ) or 0
    return AdminStatsRead(
        total_orders=total_orders,
        new_orders=new_orders,
        total_revenue=paid_revenue,
        total_products=total_products,
        total_users=db.scalar(select(func.count(RegisteredUser.telegram_id))) or 0,
    )


@router.get("/administrators", response_model=list[AdministratorRead])
def list_administrators(
    _: TelegramUser = Depends(require_owner),
    db: Session = Depends(get_db),
):
    return db.scalars(select(AdminAccount).order_by(AdminAccount.slot)).all()


@router.post(
    "/administrators",
    response_model=AdministratorRead,
    status_code=status.HTTP_201_CREATED,
)
def add_administrator(
    payload: AdministratorCreate,
    owner: TelegramUser = Depends(require_owner),
    db: Session = Depends(get_db),
):
    from app.config import settings

    if payload.telegram_id == owner.telegram_id or payload.telegram_id == settings.owner_telegram_id:
        raise HTTPException(status_code=409, detail="Владелец уже имеет права администратора")
    if db.scalar(select(AdminAccount.slot).where(AdminAccount.telegram_id == payload.telegram_id)):
        raise HTTPException(status_code=409, detail="Этот пользователь уже администратор")

    occupied = set(db.scalars(select(AdminAccount.slot)).all())
    free_slots = {1, 2} - occupied
    if not free_slots:
        raise HTTPException(status_code=409, detail="Все места дополнительных администраторов заняты")

    account = AdminAccount(slot=min(free_slots), telegram_id=payload.telegram_id)
    db.add(account)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Это место администратора уже занято") from None
    db.refresh(account)
    return account


@router.delete("/administrators/{telegram_id}")
def remove_administrator(
    telegram_id: int,
    _: TelegramUser = Depends(require_owner),
    db: Session = Depends(get_db),
):
    account = db.scalar(
        select(AdminAccount).where(AdminAccount.telegram_id == telegram_id)
    )
    if account is None:
        raise HTTPException(status_code=404, detail="Дополнительный администратор не найден")
    db.delete(account)
    db.commit()
    return {"removed": True}


@router.post("/broadcast")
async def send_broadcast(
    text: str = Form(..., min_length=1, max_length=1024),
    image: UploadFile | None = File(default=None),
    _: TelegramUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not settings.bot_token:
        raise HTTPException(status_code=503, detail="Telegram bot не настроен")
    image_bytes = None
    image_name = None
    image_type = None
    if image and image.filename:
        detected = IMAGE_TYPES.get(image.content_type or "")
        if detected is None:
            raise HTTPException(status_code=415, detail="Поддерживаются только JPEG, PNG и WebP")
        extension, validate_signature = detected
        image_bytes = await image.read(MAX_IMAGE_SIZE + 1)
        if len(image_bytes) > MAX_IMAGE_SIZE or not validate_signature(image_bytes):
            raise HTTPException(status_code=415, detail="Некорректное изображение или размер больше 8 МБ")
        image_name, image_type = f"broadcast{extension}", image.content_type

    user_ids = db.scalars(select(RegisteredUser.telegram_id)).all()
    delivered = 0
    failed = 0
    async with httpx.AsyncClient(timeout=30) as client:
        for telegram_id in user_ids:
            try:
                if image_bytes:
                    response = await client.post(
                        f"https://api.telegram.org/bot{settings.bot_token}/sendPhoto",
                        data={"chat_id": str(telegram_id), "caption": text[:1024]},
                        files={"photo": (image_name, image_bytes, image_type)},
                    )
                else:
                    response = await client.post(
                        f"https://api.telegram.org/bot{settings.bot_token}/sendMessage",
                        json={"chat_id": telegram_id, "text": text},
                    )
                if response.is_success and response.json().get("ok") is True:
                    delivered += 1
                else:
                    failed += 1
            except (httpx.HTTPError, ValueError):
                failed += 1
    return {"total": len(user_ids), "delivered": delivered, "failed": failed}
