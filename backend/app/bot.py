import asyncio
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from app.config import settings
from app.database import SessionLocal
from app.models import RegisteredUser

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
    # Reuse the exact photo already published in the store's Telegram media channel.
    # Telegram copies the channel post directly, so no manual upload or file_id is needed.
    await bot.copy_message(
        chat_id=message.chat.id,
        from_chat_id=settings.telegram_media_chat_id,
        message_id=7,
        caption=WELCOME_TEXT,
        reply_markup=keyboard,
    )


async def main():
    if not settings.bot_token:
        raise RuntimeError("Set BOT_TOKEN in the environment before starting the bot.")
    bot = Bot(token=settings.bot_token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
