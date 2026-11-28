from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models import Product, StoreOrder
from app.schemas import OrderCreate, OrderRead, ProductRead, SessionRead
from app.security import TelegramUser, get_current_user

router = APIRouter()


@router.get("/products", response_model=list[ProductRead])
def list_products(db: Session = Depends(get_db)):
    return db.scalars(
        select(Product).where(Product.is_visible.is_(True)).order_by(Product.id)
    ).all()


@router.get("/me", response_model=SessionRead)
def get_session(
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.config import settings
    from app.models import AdminAccount

    is_owner = settings.owner_telegram_id == user.telegram_id
    is_admin = is_owner or db.scalar(
        select(AdminAccount.slot).where(AdminAccount.telegram_id == user.telegram_id)
    ) is not None
    return SessionRead(
        telegram_id=user.telegram_id,
        is_admin=is_admin,
        is_owner=is_owner,
        telegram_name=user.telegram_name,
        username=user.username,
    )


@router.get("/orders", response_model=list[OrderRead])
def list_my_orders(
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(StoreOrder)
        .where(StoreOrder.telegram_id == user.telegram_id)
        .order_by(StoreOrder.created_at.desc())
    ).all()


@router.post("/orders", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    snapshots = []
    total = 0
    for item in payload.items:
        product = db.get(Product, item.product_id)
        if product is None or not product.is_visible:
            raise HTTPException(status_code=400, detail=f"Товар {item.product_id} недоступен")
        if item.size not in product.sizes or item.color not in product.colors:
            raise HTTPException(status_code=400, detail=f"Выбранный вариант товара «{product.name}» недоступен")
        line_total = product.price * item.quantity
        total += line_total
        snapshots.append(
            {
                "product_id": product.id,
                "name": product.name,
                "price": product.price,
                "size": item.size,
                "color": item.color,
                "quantity": item.quantity,
                "is_demo": product.is_demo,
            }
        )

    order = StoreOrder(
        telegram_id=user.telegram_id,
        customer_name=payload.customer_name.strip(),
        phone=payload.phone.strip(),
        city=payload.city,
        address=payload.address.strip(),
        items=snapshots,
        total_amount=total,
        payment_status="pending",
        status="new",
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/payment", status_code=501)
def create_payment_placeholder(
    order_id: int,
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(StoreOrder, order_id)
    if order is None or (order.telegram_id != user.telegram_id):
        raise HTTPException(status_code=404, detail="Заказ не найден")
    raise HTTPException(
        status_code=501,
        detail="TolovGo не подключён. Платёж не создан, статус оплаты не изменён.",
    )


@router.get("/admin/access-check", include_in_schema=False)
def admin_access_check(_: TelegramUser = Depends(require_admin)):
    return {"allowed": True}
