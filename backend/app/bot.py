import asyncio

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from app.config import settings

dp = Dispatcher()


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
async def start(message: Message):
    if not settings.webapp_url:
        await message.answer("Привет! Mini App пока не настроен. Владелец должен задать WEBAPP_URL.")
        return
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Открыть магазин",
                    web_app=WebAppInfo(url=settings.webapp_url),
                )
            ]
        ]
    )
    await message.answer("Добро пожаловать в SŌL. Найдите свою пару.", reply_markup=keyboard)


async def main():
    if not settings.bot_token:
        raise RuntimeError("Set BOT_TOKEN in the environment before starting the bot.")
    bot = Bot(token=settings.bot_token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
