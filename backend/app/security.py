import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

from fastapi import Header, HTTPException, status

from app.config import settings


@dataclass(frozen=True)
class TelegramUser:
    telegram_id: int
    telegram_name: str | None = None
    username: str | None = None


def validate_init_data(init_data: str, *, now: int | None = None) -> TelegramUser:
    if not settings.bot_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram authentication is not configured",
        )
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
        if len({key for key, _ in pairs}) != len(pairs):
            raise ValueError("duplicate initData field")
        fields = dict(pairs)
        received_hash = fields.pop("hash")
        auth_date = int(fields["auth_date"])
        user_data = json.loads(fields["user"])
        telegram_id = int(user_data["id"])
        first_name = user_data.get("first_name", "")
        last_name = user_data.get("last_name", "")
        telegram_name = " ".join(
            value.strip()
            for value in (first_name, last_name)
            if isinstance(value, str) and value.strip()
        ) or None
        username = user_data.get("username")
        if not isinstance(username, str):
            username = None
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Invalid Telegram initData") from None

    check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", settings.bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise HTTPException(status_code=401, detail="Invalid Telegram initData signature")

    current_time = int(time.time()) if now is None else now
    max_age = settings.telegram_init_data_max_age_seconds
    if auth_date > current_time + 30 or current_time - auth_date > max_age:
        raise HTTPException(status_code=401, detail="Telegram initData has expired")
    if telegram_id <= 0:
        raise HTTPException(status_code=401, detail="Invalid Telegram user")
    return TelegramUser(
        telegram_id=telegram_id,
        telegram_name=telegram_name,
        username=username,
    )


def get_current_user(
    x_telegram_init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
) -> TelegramUser:
    if not x_telegram_init_data:
        raise HTTPException(status_code=401, detail="Telegram initData is required")
    return validate_init_data(x_telegram_init_data)
