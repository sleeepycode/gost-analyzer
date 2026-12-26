# Переменные окружения

[Запуск Docker](docker.md) · [Локальная разработка](../development/local-setup.md)

Корневой [шаблон](../../.env.example) задаёт значения для подстановки в [Compose](../../docker-compose.yml). В контейнер попадают переменные, указанные в его конфигурации. Файлы `.env` из каталогов сервисов относятся к запуску этих сервисов отдельно. Не храните настоящие ключи и пароли в шаблонах.

## Backend и PostgreSQL

| Переменная | Назначение и значения |
| --- | --- |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Первичная настройка PostgreSQL. Из них Compose формирует `DATABASE_URL` для Backend |
| `DATABASE_URL` | Локально `sqlite:///./app.db`. В Compose драйвер `postgresql+psycopg`, узел `db:5432` |
| `AUTH_SECRET_KEY` | Ключ подписи JWT. Задайте случайное значение отдельно для каждой установки до выдачи токенов |
| `AUTH_TOKEN_EXPIRE_MINUTES` | По умолчанию 10 080 минут |
| `CORS_ORIGINS` | Разрешённые адреса браузера через запятую. В Compose — `localhost` и `127.0.0.1` на порту 3000 с HTTP |
| `BACKEND_PUBLIC_URL` | Адрес для получения изображений. Локально `http://127.0.0.1:8002`, в Compose `http://backend:8002` |
| `DOC_SERVICE_BASE_URL` | Локально `http://127.0.0.1:8000`, в Compose `http://doc-service:8000` |
| `ML_SERVICE_BASE_URL` | Локально `http://127.0.0.1:8001`, в Compose `http://ml-service:8001` |
| `DOC_SERVICE_TIMEOUT`, `ML_TIMEOUT` | По умолчанию 900 секунд |
| `STORAGE_DIR`, `INPUT_DIR`, `OUTPUT_DIR`, `REPORT_DIR`, `PROJECTS_DIR` | Корень и отдельные каталоги. При переносе укажите каждый путь явно |

[Шаблон Backend](../../backend/.env.example) · [Настройки Python](../../backend/app/core/config.py)

## Frontend

`VITE_API_BASE_URL` задаёт адрес API без завершающего слэша. Пустое значение включает запросы к текущему источнику. Vite проксирует их при разработке, nginx — в Docker. Переменные `VITE_*` встраиваются в клиентскую сборку и доступны браузеру. После изменения перезапустите Vite или пересоберите образ с соответствующим аргументом сборки.

## Document Service

[Настройки](../../doc-service/app/core/config.py) · [Шаблон](../../doc-service/.env.example)

- `PORT` — 8000. При ручном запуске передайте порт в Uvicorn.
- `SERVICE_URL` — адрес, используемый сервисом для HTTP-ссылок. В Compose указан `http://backend:8002`, локальный шаблон задаёт `http://127.0.0.1:8000`.
- `ML_SERVICE_URL` — `http://ml-service:8001` в Compose, `http://127.0.0.1:8001` локально.
- `UNIVERSITY_NAME`, `CITY`, `YEAR` и параметры шрифта задают значения по умолчанию. [Настройки отчёта](../specifications/formatting.md) уточняют, что берётся из черновика.

## ML Service и Ollama

[Настройки модели](../../ml-service/ml/config.py) · [Шаблон ML](../../ml-service/.env.example)

| Переменная | Назначение |
| --- | --- |
| `AI_PROVIDER` | Поставщик модели, по умолчанию `ollama` |
| `OLLAMA_BASE_URL` | Локально `http://localhost:11434`, в Compose `http://ollama:11434` |
| `OLLAMA_MODEL` | По умолчанию `qwen2.5:3b`. Задаётся в корневом `.env` для ML и проверки готовности Ollama |
| `OLLAMA_HTTPS_PROXY` | По умолчанию пусто. Для загрузки модели через прокси на хосте Docker Desktop укажите `http://host.docker.internal:ПОРТ`, заменив `ПОРТ` на порт прокси |
| `OLLAMA_AUTO_PULL` | В Compose по умолчанию `true`. Укажите `false` для ручной установки. Вне Compose автозагрузка выключена по умолчанию |
| `BACKEND_BASE_URL` | В Compose `http://backend:8002` |
| `IMAGE_ANALYSIS_MODE`, `MAX_OCR_IMAGES` | В Compose `fast` и `0`. Анализ документа пропускает OCR |
| `ENABLE_IMAGE_AI` | В Compose `false`. Генерация для изображений отключена |
| `IMAGE_DOWNLOAD_TIMEOUT` | Параметр загрузки изображений в локальном шаблоне |

После изменения настроек модели выполните `docker compose up -d`.
