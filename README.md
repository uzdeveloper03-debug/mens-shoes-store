# mens-shoes-store

Telegram Mini App магазина мужской обуви: React + TypeScript + Vite, FastAPI, PostgreSQL и бот на aiogram 3.

## Что работает

- Каталог с поиском, фильтрами категорий, карточками, цветами и размерами; корзина сохраняется между открытиями Mini App.
- Создание заказов с серверным расчётом цены и проверкой наличия выбранных вариантов.
- Профиль показывает Telegram-имя и историю заказов только текущего пользователя.
- Telegram `initData` проверяется на backend. Административные права также проверяются на backend.
- Админ-панель управляет товарами, наличием, заказами и статистикой. Товары убираются из каталога без удаления истории; только `OWNER_TELEGRAM_ID` управляет двумя дополнительными местами администраторов.
- Бот отвечает на `/start` и `/myid`. Стартовые товары помечаются как демонстрационные и добавляются только в пустой каталог.
- TolovGo **не подключён**: платежи не создаются; заказы остаются неоплаченными; отправить неоплаченный заказ нельзя.

Фотографии можно указать по URL или загрузить из админ-панели (JPEG, PNG, WebP, до 8 МБ); файлы сохраняются отдельно от базы данных в `UPLOAD_DIR`. В production настройте постоянный диск/объектное хранилище, резервное копирование и публичный HTTPS reverse proxy. Rate limiting и интеграция TolovGo требуют настройки отдельно.

## Первый запуск в GitHub Codespaces

### 1. Создать Codespace и локальный `.env`

Откройте репозиторий в Codespaces, откройте терминал в корне проекта и выполните:

```sh
cp .env.example .env
```

Заполните `.env` в редакторе Codespaces:

```dotenv
BOT_TOKEN=токен_от_BotFather
OWNER_TELEGRAM_ID=
POSTGRES_DB=mens_shoes
POSTGRES_USER=store
POSTGRES_PASSWORD=store
DATABASE_URL=postgresql+psycopg://store:store@localhost:5432/mens_shoes
WEBAPP_URL=
TELEGRAM_INIT_DATA_MAX_AGE_SECONDS=86400
API_CORS_ORIGINS=http://localhost:5173
UPLOAD_DIR=backend/uploads
```

`POSTGRES_PASSWORD=store` и соответствующий `DATABASE_URL` — только для локальной базы Codespaces. В production используйте отдельную БД и уникальные секреты. `.env` исключён из Git; не копируйте токен бота или пароль в исходники, frontend, issues или логи.

### 2. Безопасно получить ID владельца

1. Создайте бота через [@BotFather](https://t.me/BotFather) командой `/newbot` и внесите выданный токен в `BOT_TOKEN`.
2. Пока оставьте `OWNER_TELEGRAM_ID` и `WEBAPP_URL` пустыми. В терминале:

   ```sh
   cd backend
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python -m app.bot
   ```

3. Напишите боту **в личном чате** `/myid`. Бот ответит вашим числовым Telegram ID. Команда не раскрывает ID в группах.
4. Остановите процесс `Ctrl+C`, внесите полученный ID в `OWNER_TELEGRAM_ID` в `.env`. Не задавайте этот ID через frontend или Telegram-команду.

Владелец назначается серверной конфигурацией. После запуска он сможет добавить ещё не более двух администраторов в Mini App.

### 3. Запустить локальный PostgreSQL и применить миграции

В корне проекта:

```sh
docker compose up -d db
docker compose ps
alembic upgrade head
```

Compose привязывает PostgreSQL только к loopback (`127.0.0.1:5432`); не делайте порт 5432 публичным. Миграция рассчитана на локальную базу Codespaces, не на production.

### 4. Запустить frontend и открыть порт для телефона

В отдельном терминале из корня проекта:

```sh
npm ci
npm run dev -- --host 0.0.0.0 --port 5173 --strictPort
```

В панели **Ports** Codespaces найдите порт `5173`, установите для него **Visibility: Public** и скопируйте показанный HTTPS Forwarded Address. Доступ по этому адресу будет публичным для всех, у кого есть ссылка; используйте демонстрационные данные и закройте Codespace после теста. Порты `8000` и `5432` публичными не делайте.

Вставьте скопированный HTTPS-адрес без дополнительных путей в `WEBAPP_URL` файла `.env`.

### 5. Запустить API и бота

В отдельном терминале:

```sh
cd backend
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API доступен Vite-прокси на loopback; отдельный публичный порт для него не нужен. Проверка из терминала Codespaces:

```sh
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/products
```

В ещё одном терминале запустите polling бота:

```sh
cd backend
source .venv/bin/activate
python -m app.bot
```

API и бот читают `.env` при запуске. Если меняли настройки после старта, перезапустите соответствующий процесс. При первом запуске API добавит четыре товара `ДЕМО · ...`, только если таблица товаров пуста. Они отмечены как демонстрационные и видны покупателям и администратору.

### 6. Открыть Mini App на телефоне

Откройте своего бота в Telegram на телефоне, отправьте `/start` и нажмите **Открыть магазин**. Ссылка Mini App ведёт на публичный HTTPS-адрес порта 5173 Codespaces. Для проверки заказа используйте демонстрационный каталог. Браузерная версия без Telegram `initData` не сможет оформить заказ.

Публичный Codespaces URL временный. При пересоздании Codespace или изменении forwarded address обновите `WEBAPP_URL` и перезапустите бота. Не используйте публичный Codespaces preview как production-магазин.

## Переменные окружения

| Переменная | Назначение |
|---|---|
| `BOT_TOKEN` | Секрет Telegram Bot API; нужен боту и проверке подписи `initData` |
| `OWNER_TELEGRAM_ID` | Числовой ID владельца; задаётся только на сервере |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Локальная Compose-БД; пароль `store` только для разработки |
| `DATABASE_URL` | Подключение backend и Alembic к PostgreSQL |
| `WEBAPP_URL` | Публичный HTTPS URL приложения, используемый кнопкой бота |
| `TELEGRAM_INIT_DATA_MAX_AGE_SECONDS` | Максимальный возраст Telegram `initData` |
| `API_CORS_ORIGINS` | Разрешённые браузерные origin для прямых cross-origin запросов; через Vite `/api` проксируется с того же origin |
| `UPLOAD_DIR` | Папка для файлов изображений товаров; в production подключите постоянное хранилище |

TolovGo переменных пока нет намеренно: точные URL, формат подписей, callback и секреты должны быть взяты из официальной документации провайдера.

## Проверки и локальная разработка

```sh
npm run build
cd backend
pip install -r requirements-dev.txt
PYTHONPATH=. python -m unittest discover -s tests -v
python -m compileall -q app migrations tests
```

Публичный каталог: `GET /api/products`. Заказы и административные маршруты требуют заголовок `X-Telegram-Init-Data`. История заказов доступна через `GET /api/orders` только авторизованному владельцу этих заказов. Для локального браузерного просмотра каталог доступен, но создание заказов требует запуска Mini App внутри Telegram.

## До публикации магазина

1. Развернуть frontend и API на постоянном HTTPS-домене; настроить reverse proxy для `/api`, корректный CORS и ограничения частоты запросов.
2. Использовать production PostgreSQL, отдельные случайные секреты и защищённое хранилище; проверить backup/restore. Перед применением миграций к существующей БД проверить схему и сделать резервную копию.
3. Задать production `BOT_TOKEN`, `OWNER_TELEGRAM_ID`, `DATABASE_URL`, `WEBAPP_URL` и разрешённые origin; настроить запуск бота как обслуживаемого процесса либо webhook.
4. Настроить реальные товары, фотографии и условия доставки; демо-товары скрыть или удалить через админ-панель.
5. Подключать TolovGo только по официальной документации: создание полной предоплаты, проверка подлинности callback/статуса на backend, защита от повторной обработки и тестирование отказов. До этого заказы остаются неоплаченными.
6. Провести отдельную проверку безопасности, мониторинга, логирования и восстановления после сбоев перед открытием магазина покупателям.

## Структура

```text
.
├── backend/
│   ├── app/            # FastAPI, модели, Telegram auth и aiogram bot
│   ├── migrations/     # Версионируемые миграции Alembic
│   └── tests/
├── src/                # React Telegram Mini App
├── alembic.ini
├── .env.example
├── docker-compose.yml
└── vite.config.ts
```
