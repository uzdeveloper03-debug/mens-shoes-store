
import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from aiogram import Bot
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.bot import dp
from app.config import settings
from app.database import SessionLocal
from app.models import Product
from app.routers import admin, store


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


STARTER_PRODUCTS = [
    {
        "name": "ДЕМО · Кроссовки Form 01",
        "description": "Демонстрационная модель. Лаконичный силуэт и мягкая посадка для городского ритма.",
        "price": 689000,
        "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=80",
        "category": "Спортивная",
        "colors": ["Чёрный", "Молочный"],
        "sizes": [40, 41, 42, 43, 44, 45],
        "is_demo": True,
    },
    {
        "name": "ДЕМО · Кеды Court Low",
        "description": "Демонстрационная модель. Чистые линии и лёгкая подошва для повседневного гардероба.",
        "price": 549000,
        "image_url": "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?auto=format&fit=crop&w=900&q=80",
        "category": "Повседневная",
        "colors": ["Белый", "Песочный"],
        "sizes": [39, 40, 41, 42, 43, 44],
        "is_demo": True,
    },
    {
        "name": "ДЕМО · Дерби Modern",
        "description": "Демонстрационная модель. Современная интерпретация классики из гладкой кожи.",
        "price": 829000,
        "image_url": "https://images.unsplash.com/photo-1614252235316-8c857d38b5f4?auto=format&fit=crop&w=900&q=80",
        "category": "Классика",
        "colors": ["Тёмно-коричневый", "Чёрный"],
        "sizes": [40, 41, 42, 43, 44],
        "is_demo": True,
    },
    {
        "name": "ДЕМО · Кроссовки Trail 02",
        "description": "Демонстрационная модель. Выразительная фактура для длинных маршрутов по городу.",
        "price": 759000,
        "image_url": "https://images.unsplash.com/photo-1552346154-21d32810aba3?auto=format&fit=crop&w=900&q=80",
        "category": "Спортивная",
        "colors": ["Оливковый", "Графит"],
        "sizes": [40, 41, 42, 43, 44, 45],
        "is_demo": True,
    },
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    # Добавляем демонстрационные товары, только если каталог пустой.
    with SessionLocal() as db:
        if db.query(Product).count() == 0:
            db.add_all(
                Product(**product)
                for product in STARTER_PRODUCTS
            )
            db.commit()

    bot = None
    polling_task = None

    # Запускаем Telegram-бота, если указан BOT_TOKEN.
    if settings.bot_token:
        bot = Bot(token=settings.bot_token)

        try:
            # Отключаем webhook перед запуском polling.
            await bot.delete_webhook(drop_pending_updates=False)

            polling_task = asyncio.create_task(
                dp.start_polling(
                    bot,
                    handle_signals=False,
                )
            )

            logger.info("Telegram bot polling started")

        except Exception:
            await bot.session.close()
            raise
    else:
        logger.warning("BOT_TOKEN is not configured. Telegram bot was not started.")

    try:
        yield
    finally:
        # Останавливаем бота при завершении FastAPI.
        if polling_task:
            polling_task.cancel()

            with suppress(asyncio.CancelledError):
                await polling_task

        if bot:
            await bot.session.close()

        logger.info("Application shutdown complete")


app = FastAPI(
    title="SŌL Store API",
    version="0.1.0",
    description="Backend for the SŌL Telegram Mini App.",
    lifespan=lifespan,
)


app.mount(
    "/uploads",
    StaticFiles(
        directory=settings.upload_dir,
        check_dir=False,
    ),
    name="uploads",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=[
        "Content-Type",
        "X-Telegram-Init-Data",
    ],
)


app.include_router(store.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok"}
