# Backend

[Запуск всех сервисов](../README.md#быстрый-запуск) · [API](../docs/api/README.md) · [Проверки](../docs/development/testing.md)

FastAPI обслуживает авторизацию, профиль, справочники, каталог, версии черновиков и задачи. SQLAlchemy хранит метаданные в БД. [Файлы проектов](../docs/architecture/storage.md) требуют отдельного хранилища.

Для разработки задайте `AUTH_SECRET_KEY` и `DATABASE_URL` в `backend/.env`. Для изолированного запуска подходит `sqlite:///./app.db`. В Compose используется [PostgreSQL](docs/POSTGRES_SETUP.md). Для новой базы Compose примените [миграции](../docs/development/migrations.md) до первого старта приложения.

## Запуск из каталога backend

После [подготовки окружения](../docs/development/local-setup.md) выполните команду в PowerShell.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

Проверьте [состояние сервиса](http://127.0.0.1:8002/health) и [Swagger UI](http://127.0.0.1:8002/docs).
