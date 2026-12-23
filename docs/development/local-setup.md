# Локальная разработка

[Документация](../README.md) · [Запуск всего стека в Docker](../deployment/docker.md)

Используйте этот вариант для работы с исходниками отдельных сервисов. Команды рассчитаны на PowerShell. Каждый блок запускайте из корня репозитория в отдельной вкладке терминала. Не запускайте одновременно два процесса на одном порту.

## Подготовка Python

В Docker используется Python 3.12. Для каждого Python-сервиса создайте отдельное окружение. В примере указан Backend. Для остальных повторите блок с `doc-service` и `ml-service` вместо `backend`.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Запуск через путь к интерпретатору не требует активации окружения. Для ML дополнительно прочитайте [заметки о CPU-сборке](../../ml-service/README.md).

## 1. Ollama и ML Service

Для локальной генерации запустите Ollama. Если служба уже слушает порт 11434, повторный запуск `ollama serve` не нужен. В другом терминале выполните команды ниже.

```powershell
ollama pull qwen2.5:3b
ollama list
Set-Location ml-service
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

## 2. Document Service

```powershell
Set-Location doc-service
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Для PDF требуется доступный конвертер. В [Docker-образ](../../doc-service/Dockerfile) включён LibreOffice.

## 3. Backend

Укажите в `backend/.env` собственный `AUTH_SECRET_KEY` и выберите БД. Для чистого локального запуска можно оставить `DATABASE_URL=sqlite:///./app.db`. При существующей БД сначала [проверьте миграции](migrations.md). Для пустой локальной SQLite таблицы создаются при запуске приложения.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002 --reload
```

## 4. Frontend

Используйте Node.js с npm. В [Dockerfile Frontend](../../frontend/Dockerfile) сборка выполняется на Node.js 20. Оставьте `VITE_API_BASE_URL` пустым для прокси Vite.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Откройте [интерфейс](http://127.0.0.1:3000/) и [проверку интеграций](http://127.0.0.1:8002/health). Для работы только над UI можно запустить зависимости командой `docker compose up -d backend` из корня, если база уже подготовлена, а порт 3000 свободен.
