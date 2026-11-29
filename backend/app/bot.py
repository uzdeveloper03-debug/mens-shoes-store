import asyncio
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import ChannelPost, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from app.config import settings
from app.database import SessionLocal
from app.models import RegisteredUser, StoreSetting

dp = Dispatcher()

WELCOME_TEXT = """👟 Добро пожаловать в QADAM SHOP!

Рады видеть вас! 💚

Здесь начинается ваш путь к идеальной паре обуви.

🔥 В нашем магазине вас ждут:
• Стильные кроссовки и обувь
• Актуальные модели
• Удобный выбор и оформление заказа
• Быстрая связь с поддержкой

🛍 Выбирайте свою пару, оформляйте заказ и шагайте с комфортом!

QADAM SHOP — твой стиль начинается с первого шага! 💚

👇 Выберите нужный раздел в меню ниже."""


def remember_user(message: Message) -> None:
    user = message.from_user
    if user is None:
        return
    with SessionLocal() as db:
        record = db.get(RegisteredUser, user.id)
        now = datetime.now(timezone.utc)
        if record is None:
            record = RegisteredUser(
                telegram_id=user.id,
                first_name=user.full_name[:160] if user.full_name else None,
                username=user.username,
                created_at=now,
                last_seen_at=now,
            )
            db.add(record)
        else:
            record.first_name = user.full_name[:160] if user.full_name else None
            record.username = user.username
            record.last_seen_at = now
        db.commit()



@dp.channel_post()
async def save_welcome_banner(message: Message):
    """Remember the latest photo posted to the configured media channel."""
    if not message.photo or not settings.telegram_media_chat_id:
        return
    configured = settings.telegram_media_chat_id.strip()
    chat_matches = (
        str(message.chat.id) == configured
        or (message.chat.username and f"@{message.chat.username}".lower() == configured.lower())
    )
    if not chat_matches:
        return
    file_id = message.photo[-1].file_id
    with SessionLocal() as db:
        setting = db.get(StoreSetting, "welcome_banner_file_id")
        if setting is None:
            db.add(StoreSetting(key="welcome_banner_file_id", value=file_id))
        else:
            setting.value = file_id
        db.commit()


@dp.message(Command("myid"))
async def show_telegram_id(message: Message):
    if message.chat.type != "private":
        await message.answer("Напишите /myid в личном чате с ботом.")
        return
    if message.from_user is None:
        await message.answer("Не удалось определить Telegram ID.")
        return
    await message.answer(f"Ваш Telegram ID: {message.from_user.id}")


@dp.message(CommandStart())
async def start(message: Message, bot: Bot):
    remember_user(message)
    if not settings.webapp_url:
        await message.answer("Привет! Mini App пока не настроен. Владелец должен задать WEBAPP_URL.")
        return
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="Открыть магазин", web_app=WebAppInfo(url=settings.webapp_url))
        ]]
    )
    with SessionLocal() as db:
        banner = db.get(StoreSetting, "welcome_banner_file_id")
        banner_file_id = banner.value if banner else None
    if banner_file_id:
        await bot.send_photo(
            chat_id=message.chat.id,
            photo=banner_file_id,
            caption=WELCOME_TEXT,
            reply_markup=keyboard,
        )
    else:
        await message.answer(WELCOME_TEXT, reply_markup=keyboard)


async def main():
    if not settings.bot_token:
        raise RuntimeError("Set BOT_TOKEN in the environment before starting the bot.")
    bot = Bot(token=settings.bot_token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
