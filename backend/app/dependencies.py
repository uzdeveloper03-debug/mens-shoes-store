from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AdminAccount
from app.security import TelegramUser, get_current_user


def require_admin(
    user: TelegramUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TelegramUser:
    if settings.owner_telegram_id == user.telegram_id:
        return user
    if db.scalar(select(AdminAccount.slot).where(AdminAccount.telegram_id == user.telegram_id)) is not None:
        return user
    raise HTTPException(status_code=403, detail="Administrator access required")


def require_owner(user: TelegramUser = Depends(get_current_user)) -> TelegramUser:
    if settings.owner_telegram_id is None:
        raise HTTPException(status_code=503, detail="OWNER_TELEGRAM_ID is not configured")
    if user.telegram_id != settings.owner_telegram_id:
        raise HTTPException(status_code=403, detail="Owner access required")
    return user
