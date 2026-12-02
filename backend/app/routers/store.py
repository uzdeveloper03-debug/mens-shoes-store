import hashlib
import secrets
import hmac
import time
from datetime import datetime, timezone
from mimetypes import guess_type
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import require_admin
from app.models import BonusTransaction, Product, ReferralProfile, ReferralReward, RegisteredUser, StoreOrder
from app.schemas import OrderCreate, OrderRead, ProductRead, ReferralProfileRead, SessionRead
from app.security import TelegramUser, get_current_user

router = APIRouter()
TOLOVGO_API = "https://pay.tolovgo.uz/api"
TOLOVGO_CALLBACK_MAX_AGE_SECONDS = 300


@router.get("/media/{file_id}")
async def get_telegram_product_image(file_id: str):
    if not settings.bot_token:
        raise HTTPException(status_code=503, detail="Telegram bot is not configured")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            file_response = await client.get(
                f"https://api.telegram.org/bot{settings.bot_token}/getFile",
                params={"file_id": file_id},
            )
            file_response.raise_for_status()
            file_payload = file_response.json()
            if file_payload.get("ok") is not True:
                raise HTTPException(status_code=404, detail="Image not found")
            file_path = file_payload.get("result", {}).get("file_path")
            if not isinstance(file_path, str) or not file_path.startswith("documents/"):
                raise HTTPException(status_code=404, detail="Image not found")
            image_response = await client.get(
                f"https://api.telegram.org/file/bot{settings.bot_token}/{file_path}"
            )
            image_response.raise_for_status()
            image_content = image_response.content
    except HTTPException:
        raise
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not load image from Telegram") from None

    if len(image_content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image is too large")
    media_type = guess_type(file_path)[0] or "application/octet-stream"
    return Response(
        content=image_content,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


async def _get_tolovgo_status(external_order_id: int) -> dict:
    if not settings.tolovgo_api_key:
        raise HTTPException(status_code=503, detail="TolovGo API key не настроен")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{TOLOVGO_API}/status/{external_order_id}",
                headers={"X-Api-Key": settings.tolovgo_api_key},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=502, detail="Не удалось проверить платёж в TolovGo") from None
    if not isinstance(payload, dict) or payload.get("ok") is False:
        raise HTTPException(status_code=502, detail="TolovGo вернул некорректный ответ о платеже")
    return payload


def _sync_payment_status(order: StoreOrder, provider_status: str, provider_amount: int) -> None:
    if provider_amount != order.total_amount:
        raise HTTPException(status_code=409, detail="Сумма платежа не совпадает с суммой заказа")
    # Payment and refund states are terminal: stale provider polling must not
    # resurrect a manually refunded order or undo a confirmed payment.
    if order.payment_status == "refunded":
        return
    if order.payment_status == "paid" and provider_status != "refunded":
        return
    if provider_status in {"paid", "expired", "cancelled", "refunded"}:
        order.payment_status = provider_status


def _ensure_referral_profile(db: Session, telegram_id: int) -> ReferralProfile:
    profile = db.get(ReferralProfile, telegram_id)
    if profile is None:
        profile = ReferralProfile(telegram_id=telegram_id, referral_code=secrets.token_urlsafe(9))
        db.add(profile)
        db.flush()
    return profile


def _restore_order_bonus(db: Session, order: StoreOrder) -> None:
    if not order.bonus_used:
        return
    profile = db.scalar(select(ReferralProfile).where(ReferralProfile.telegram_id == order.telegram_id).with_for_update())
    restored_total = db.scalar(select(func.coalesce(func.sum(BonusTransaction.amount), 0)).where(
        BonusTransaction.order_id == order.id,
        BonusTransaction.kind == "restored",
        BonusTransaction.telegram_id == order.telegram_id,
    )) or 0
    restore_delta = max(0, order.bonus_used - restored_total)
    if profile is not None and restore_delta:
        profile.bonus_balance += restore_delta
        db.add(BonusTransaction(telegram_id=order.telegram_id, order_id=order.id, amount=restore_delta, kind="restored", note="Возврат бонусов за отменённый или возвращённый заказ"))


def _reverse_referral_reward(db: Session, order: StoreOrder, reason: str) -> None:
    reward = db.scalar(
        select(ReferralReward).where(ReferralReward.order_id == order.id).with_for_update()
    )
    if reward is None:
        return
    remaining_reward = max(0, reward.reward_amount - reward.reversed_amount)
    if remaining_reward <= 0:
        return
    inviter = db.scalar(
        select(ReferralProfile)
        .where(ReferralProfile.telegram_id == reward.referrer_telegram_id)
        .with_for_update()
    )
    # Never create a debt: revoke only bonuses that are still available.
    amount_to_revoke = min(inviter.bonus_balance, remaining_reward) if inviter else 0
    if inviter is not None:
        inviter.bonus_balance -= amount_to_revoke
    # Mark the whole reward as reversed, even if some of it was already spent.
    reward.reversed_amount = reward.reward_amount
    if amount_to_revoke:
        db.add(BonusTransaction(
            telegram_id=reward.referrer_telegram_id,
            order_id=order.id,
            amount=-amount_to_revoke,
            kind="revoked",
            note=f"{reason} · заказ №{order.id}",
        ))


def _release_unpaid_order(db: Session, order: StoreOrder) -> None:
    # A refund is not an unpaid-order failure. Refunds must never change bonus
    # balances automatically; admins review and adjust them manually.
    if order.payment_status == "refunded":
        return
    _restore_order_bonus(db, order)
    if order.discount_amount:
        profile = db.scalar(
            select(ReferralProfile)
            .where(ReferralProfile.telegram_id == order.telegram_id)
            .with_for_update()
        )
        other_paid_discount = db.scalar(select(StoreOrder.id).where(
            StoreOrder.telegram_id == order.telegram_id,
            StoreOrder.payment_status == "paid",
            StoreOrder.discount_amount > 0,
            StoreOrder.id != order.id,
        ).limit(1))
        if profile is not None and other_paid_discount is None:
            profile.discount_used = False


def _apply_paid_order(db: Session, order: StoreOrder) -> None:
    profile = db.get(ReferralProfile, order.telegram_id)
    if profile is None:
        return
    if order.bonus_used:
        # The bonus was reserved at checkout; this ledger entry records its final use.
        exists = db.scalar(select(BonusTransaction.id).where(
            BonusTransaction.order_id == order.id,
            BonusTransaction.kind == "spent",
        ))
        if not exists:
            db.add(BonusTransaction(
                telegram_id=order.telegram_id, order_id=order.id,
                amount=-order.bonus_used, kind="spent", note="Оплата заказа бонусами",
            ))
    if profile.referred_by is None or order.total_amount + order.bonus_used <= 0:
        return
    exists = db.scalar(select(ReferralReward.id).where(ReferralReward.order_id == order.id))
    if exists:
        return
    # Reward is 5% of the order value after the first-order discount,
    # including the portion settled with previously earned bonuses.
    eligible_amount = order.total_amount + order.bonus_used
    reward = eligible_amount * 5 // 100
    if reward <= 0:
        return
    inviter = db.scalar(select(ReferralProfile).where(
        ReferralProfile.telegram_id == profile.referred_by
    ).with_for_update())
    if inviter is None:
        return
    inviter.bonus_balance += reward
    db.add(ReferralReward(
        order_id=order.id, referrer_telegram_id=inviter.telegram_id,
        referred_telegram_id=order.telegram_id, reward_amount=reward,
    ))
    db.add(BonusTransaction(
        telegram_id=inviter.telegram_id, order_id=order.id,
        amount=reward, kind="earned", note=f"Бонус за заказ приглашённого пользователя №{order.id}",
    ))


def _valid_callback_signature(request: Request, raw_body: bytes) -> bool:
    secret = settings.tolovgo_webhook_secret
    timestamp = request.headers.get("X-Rox-Timestamp", "")
    signature = request.headers.get("X-Rox-Signature", "")
    if not secret or not timestamp or not signature.startswith("sha256="):
        return False
    try:
        timestamp_int = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - timestamp_int) > TOLOVGO_CALLBACK_MAX_AGE_SECONDS:
        return False
    signed_payload = timestamp.encode("ascii") + b"." + raw_body
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), signed_payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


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
    from app.models import AdminAccount

    registered = db.get(RegisteredUser, user.telegram_id)
    now = datetime.now(timezone.utc)
    if registered is None:
        registered = RegisteredUser(telegram_id=user.telegram_id, first_name=user.telegram_name, username=user.username, created_at=now, last_seen_at=now)
        db.add(registered)
    else:
        registered.first_name = user.telegram_name
        registered.username = user.username
        registered.last_seen_at = now
    db.commit()

    _ensure_referral_profile(db, user.telegram_id)
    db.commit()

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


@router.get("/referral", response_model=ReferralProfileRead)
def get_referral_profile(user: TelegramUser = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = _ensure_referral_profile(db, user.telegram_id)
    invited_count = db.query(ReferralProfile).filter(ReferralProfile.referred_by == user.telegram_id).count()
    rewards = db.scalars(select(ReferralReward).where(ReferralReward.referrer_telegram_id == user.telegram_id).order_by(ReferralReward.id.desc())).all()
    transactions = db.scalars(select(BonusTransaction).where(BonusTransaction.telegram_id == user.telegram_id).order_by(BonusTransaction.created_at.desc()).limit(50)).all()
    db.commit()
    return ReferralProfileRead(
        referral_code=profile.referral_code,
        referral_link=f"https://t.me/qadamshopbot?start=ref_{profile.referral_code}",
        bonus_balance=profile.bonus_balance,
        invited_count=invited_count,
        successful_orders=len(rewards),
        total_earned=sum(item.reward_amount - item.reversed_amount for item in rewards),
        first_purchase_discount_eligible=profile.referred_by is not None and not profile.discount_used,
        transactions=[{"id": item.id, "amount": item.amount, "kind": item.kind, "note": item.note, "created_at": item.created_at.isoformat()} for item in transactions],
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

    _ensure_referral_profile(db, user.telegram_id)
    # Serialize checkout attempts for this customer to prevent concurrent
    # orders from spending the same bonus balance or using the first-order discount twice.
    profile = db.scalar(
        select(ReferralProfile)
        .where(ReferralProfile.telegram_id == user.telegram_id)
        .with_for_update()
    )
    discount = total * 5 // 100 if profile.referred_by is not None and not profile.discount_used else 0
    discounted_total = total - discount
    if payload.bonus_to_use > profile.bonus_balance:
        raise HTTPException(status_code=400, detail="На бонусном счёте недостаточно средств")
    if payload.bonus_to_use > discounted_total:
        raise HTTPException(status_code=400, detail="Бонусы не могут превышать сумму заказа после скидки")
    payable_total = discounted_total - payload.bonus_to_use
    order = StoreOrder(
        telegram_id=user.telegram_id,
        customer_name=payload.customer_name.strip(),
        phone=payload.phone.strip(),
        city=payload.city,
        address=payload.address.strip(),
        items=snapshots,
        total_amount=payable_total,
        discount_amount=discount,
        bonus_used=payload.bonus_to_use,
        payment_status="paid" if payable_total == 0 else "pending",
        status="new",
    )
    db.add(order)
    if payload.bonus_to_use:
        profile.bonus_balance -= payload.bonus_to_use
    if discount:
        profile.discount_used = True
    db.flush()
    if payload.bonus_to_use:
        db.add(BonusTransaction(
            telegram_id=user.telegram_id,
            order_id=order.id,
            amount=-payload.bonus_to_use,
            kind="spent",
            note=f"Резерв бонусов для заказа №{order.id}",
        ))
    if payable_total == 0:
        _apply_paid_order(db, order)
    db.commit()
    db.refresh(order)
    return order


@router.post("/orders/{order_id}/payment")
async def create_order_payment(
    order_id: int,
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(StoreOrder, order_id)
    if order is None or order.telegram_id != user.telegram_id:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.payment_status == "paid":
        return {"payment_status": "paid", "pay_url": None}
    if order.total_amount == 0:
        return {"payment_status": "paid", "pay_url": None}
    if not settings.tolovgo_api_key or not settings.tolovgo_webhook_secret:
        raise HTTPException(status_code=503, detail="TolovGo ещё не настроен на сервере")
    if not 1_000 <= order.total_amount <= 99_999_999:
        raise HTTPException(status_code=400, detail="TolovGo принимает платежи от 1 000 до 99 999 999 сум")

    now = datetime.now(timezone.utc)
    if (
        order.tolovgo_order_id
        and order.tolovgo_pay_url
        and order.tolovgo_payment_created_at
        and (now - order.tolovgo_payment_created_at).total_seconds() < 55 * 60
    ):
        provider = await _get_tolovgo_status(order.tolovgo_order_id)
        provider_status = str(provider.get("status", ""))
        provider_amount = int(provider.get("amount", -1))
        _sync_payment_status(order, provider_status, provider_amount)
        if provider_status == "paid":
            _apply_paid_order(db, order)
            db.commit()
            return {"payment_status": "paid", "pay_url": None}
        if provider_status in {"cancelled", "expired", "refunded"}:
            _release_unpaid_order(db, order)
            db.commit()
        if provider_status == "pending":
            db.commit()
            return {
                "payment_status": "pending",
                "pay_url": order.tolovgo_pay_url,
                "tolovgo_order_id": order.tolovgo_order_id,
            }

    callback_url = f"{settings.api_public_url.rstrip('/')}/api/payments/tolovgo/callback"
    return_url = settings.webapp_url or None
    form_data = {
        "amount": str(order.total_amount),
        "note": f"SŌL Store · Заказ #{order.id}",
        "callback_url": callback_url,
    }
    if return_url:
        form_data["return_url"] = return_url

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                f"{TOLOVGO_API}/create",
                headers={"X-Api-Key": settings.tolovgo_api_key},
                data=form_data,
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=502, detail="Не удалось создать платёж в TolovGo") from None

    if (
        not isinstance(payload, dict)
        or payload.get("ok") is not True
        or payload.get("status") != "pending"
        or int(payload.get("amount", -1)) != order.total_amount
        or not payload.get("order_id")
        or not isinstance(payload.get("pay_url"), str)
    ):
        raise HTTPException(status_code=502, detail="TolovGo вернул некорректные данные платежа")

    pay_url = payload["pay_url"]
    parsed_url = urlparse(pay_url)
    if parsed_url.scheme != "https" or parsed_url.hostname != "pay.tolovgo.uz":
        raise HTTPException(status_code=502, detail="TolovGo вернул небезопасную ссылку оплаты")

    order.tolovgo_order_id = int(payload["order_id"])
    order.tolovgo_pay_url = pay_url
    order.tolovgo_payment_created_at = now
    order.payment_status = "pending"
    db.commit()
    return {
        "payment_status": "pending",
        "pay_url": pay_url,
        "tolovgo_order_id": order.tolovgo_order_id,
    }


@router.get("/orders/{order_id}/payment-status")
async def refresh_order_payment_status(
    order_id: int,
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(StoreOrder, order_id)
    if order is None or order.telegram_id != user.telegram_id:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    # Continue syncing paid orders too: TolovGo may later report a full refund.
    if not order.tolovgo_order_id:
        return {"payment_status": order.payment_status}
    provider = await _get_tolovgo_status(order.tolovgo_order_id)
    provider_status = str(provider.get("status", ""))
    provider_amount = int(provider.get("amount", -1))
    _sync_payment_status(order, provider_status, provider_amount)
    if provider_status == "paid":
        _apply_paid_order(db, order)
    elif provider_status in {"cancelled", "expired", "refunded"}:
        _release_unpaid_order(db, order)
    db.commit()
    return {"payment_status": order.payment_status}


@router.get("/payments/tolovgo/callback")
async def tolovgo_callback(request: Request, db: Session = Depends(get_db)):
    raw_query = request.scope.get("query_string", b"")
    if not _valid_callback_signature(request, raw_query):
        raise HTTPException(status_code=401, detail="Invalid TolovGo callback signature")
    if request.headers.get("X-Rox-Event") != "order.paid":
        raise HTTPException(status_code=400, detail="Unsupported TolovGo callback event")

    try:
        callback_status = request.query_params.get("status", "")
        external_order_id = int(request.query_params.get("order_id", ""))
        callback_amount = int(request.query_params.get("amount", ""))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid TolovGo callback parameters") from None

    if callback_status != "paid":
        raise HTTPException(status_code=400, detail="Callback is not a paid event")

    order = db.scalar(
        select(StoreOrder)
        .where(StoreOrder.tolovgo_order_id == external_order_id)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Local order not found")

    if callback_amount != order.total_amount:
        raise HTTPException(status_code=409, detail="Callback amount does not match the order")

    # A repeated callback for an already-paid order is safe to acknowledge.
    # The row lock prevents concurrent duplicate callbacks from racing.
    if order.payment_status == "paid":
        return {"ok": True, "duplicate": True}

    provider = await _get_tolovgo_status(external_order_id)
    provider_status = str(provider.get("status", ""))
    provider_amount = int(provider.get("amount", -1))
    _sync_payment_status(order, provider_status, provider_amount)
    if provider_status != "paid":
        raise HTTPException(status_code=409, detail="TolovGo has not confirmed the payment")
    _apply_paid_order(db, order)
    db.commit()
    return {"ok": True, "duplicate": False}


@router.get("/admin/access-check", include_in_schema=False)
def admin_access_check(_: TelegramUser = Depends(require_admin)):
    return {"allowed": True}
