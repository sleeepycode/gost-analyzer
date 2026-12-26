# Документация ГОСТ Analyzer

[Главная](../README.md) · [Первый запуск](../README.md#быстрый-запуск) · [История изменений](../CHANGELOG.md)

## Работа с проектами

[Руководство со скриншотами](user-guide/README.md) · [Личный кабинет](user-guide/account.md) · [Мои проекты](user-guide/projects.md)

- Для работы с нуля откройте [редактор](user-guide/editor.md). После сохранения доступен [экспорт в Word и PDF](user-guide/export.md).
- Если документ уже написан в Word, используйте [мастер обработки DOCX](user-guide/document-upload.md).

## Техническая документация

| Задача | Материалы |
| --- | --- |
| Разобраться в устройстве приложения | [Архитектура](architecture/overview.md) · [Сервисы](architecture/services.md) · [Жизненный цикл документа](architecture/document-lifecycle.md) |
| Найти данные | [Схема базы](architecture/database.md) · [Файловое хранилище](architecture/storage.md) |
| Подключить клиент | [API](api/README.md) · [Авторизация](api/authentication.md) · [Кабинет](api/users.md) · [Проекты](api/projects.md) · [Задачи](api/tasks.md) |
| Проверить интеграции | [Document Service](api/doc-service.md) · [ML Service](api/ml-service.md) · [OCR](../ml-service/docs/ocr-fallback.md) |
| Изменить экспорт | [Формат черновика](specifications/document-draft.md) · [Оформление Word](specifications/formatting.md) |
| Запустить и обслуживать приложение | [Docker](deployment/docker.md) · [Переменные окружения](deployment/environment.md) · [CI](deployment/ci.md) · [Диагностика](deployment/troubleshooting.md) |
| Подготовить изменения | [Локальный запуск](development/local-setup.md) · [Миграции](development/migrations.md) · [Тестирование](development/testing.md) · [CI](deployment/ci.md) · [Git](development/git-workflow.md) · [Правила участия](../CONTRIBUTING.md) |

Инструкции компонентов — [Frontend](../frontend/README.md), [Backend](../backend/README.md), [Document Service](../doc-service/README.md) и [ML Service](../ml-service/README.md).

## Обновление базы данных

В [Compose](../docker-compose.yml) используется PostgreSQL 16. При самостоятельном запуске Backend без переопределения `DATABASE_URL` используется SQLite. Перед проверкой убедитесь, что выбрана нужная база.

Для существующей установки Compose сделайте резервную копию PostgreSQL и тома `backend_storage` (имя с префиксом проекта смотрите в `docker volume ls`). Сохраните действующие параметры подключения. Из корня репозитория подготовьте новый образ и проверьте версии миграций.

```powershell
docker compose up -d --wait db
docker compose build backend
docker compose run --rm --no-deps backend alembic current
docker compose run --rm --no-deps backend alembic heads
```

Если таблицы уже есть, а `current` не показывает ревизию, остановитесь и сопоставьте схему с [миграциями](../backend/alembic/versions/). При старте [Backend создаёт отсутствующие таблицы](../backend/app/core/db.py) через `create_all()`. Этот механизм не записывает версию Alembic. Повторное создание таблиц миграциями может завершиться ошибкой.

Если база отслеживается Alembic и текущая ревизия отстаёт, остановите запись в приложение и примените миграции до запуска новой версии Backend.

```powershell
docker compose stop frontend backend
docker compose run --rm --no-deps backend alembic upgrade head
docker compose run --rm --no-deps backend alembic current
```

После успешного обновления до ревизии из `heads` выполните `docker compose up -d --build` и проверьте `docker compose ps`.
