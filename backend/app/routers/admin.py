import hashlib
import time
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.dependencies import require_admin, require_owner
from app.models import AdminAccount, Product, StoreOrder
from app.schemas import (
    AdminStatsRead,
    AdministratorCreate,
    AdministratorRead,
    OrderRead,
    OrderStatusUpdate,
    ProductCreate,
    ProductRead,
    ProductUpdate,
)
from app.security import TelegramUser

router = APIRouter(prefix="/admin")
MAX_IMAGE_SIZE = 8 * 1024 * 1024
IMAGE_TYPES = {
    "image/jpeg": (".jpg", lambda data: data.startswith(b"\\xff\\xd8\\xff")),
    "image/png": (".png", lambda data: data.startswith(b"\\x89PNG\\r\\n\\x1a\\n")),
    "image/webp": (".webp", lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP"),
}
CLOUDINARY_UPLOAD_URL = "https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
CLOUDINARY_FOLDER = "sol-store/products"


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

    if not all((settings.cloudinary_cloud_name, settings.cloudinary_api_key, settings.cloudinary_api_secret)):
        raise HTTPException(
            status_code=503,
            detail="Постоянное хранилище изображений не настроено. Добавьте Cloudinary в Environment Render.",
        )

    timestamp = int(time.time())
    public_id = uuid4().hex
    signed_params = {
        "folder": CLOUDINARY_FOLDER,
        "public_id": public_id,
        "timestamp": timestamp,
    }
    signature_base = "&".join(
        f"{key}={signed_params[key]}" for key in sorted(signed_params)
    ) + settings.cloudinary_api_secret
    signature = hashlib.sha1(signature_base.encode("utf-8")).hexdigest()
    form_data = {
        **{key: str(value) for key, value in signed_params.items()},
        "api_key": settings.cloudinary_api_key,
        "signature": signature,
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                CLOUDINARY_UPLOAD_URL.format(cloud_name=settings.cloudinary_cloud_name),
                data=form_data,
                files={"file": (f"{public_id}{extension}", content, image.content_type)},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="Не удалось сохранить изображение в Cloudinary. Проверьте настройки хранилища.",
        ) from None

    image_url = payload.get("secure_url") if isinstance(payload, dict) else None
    if not isinstance(image_url, str) or not image_url.startswith("https://"):
        raise HTTPException(status_code=502, detail="Cloudinary вернул некорректную ссылку на изображение")
    return {"image_url": image_url}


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
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order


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
