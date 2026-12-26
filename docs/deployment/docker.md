# Развёртывание через Docker Compose

[Документация](../README.md) · [Чистая установка](../../README.md#быстрый-запуск) · [Переменные](environment.md) · [CI](ci.md) · [Диагностика](troubleshooting.md)

Команды выполняются в PowerShell в корне репозитория. Для всех шести сервисов нужен работающий Docker с Linux-контейнерами и Compose с поддержкой `--wait`. Отдельно устанавливать Python, npm, PostgreSQL и LibreOffice на хост для этой конфигурации не требуется.

## Подготовка

```powershell
docker version
docker compose version
docker compose config --quiet
docker compose config --services
```

Сверьте список с [картой сервисов](../architecture/services.md). Первая сборка ML Service устанавливает CPU-версии PyTorch и библиотеки OCR. ML Service запускается вместе с Ollama и скачивает отсутствующую модель в фоне. Проверка готовности Ollama вызывает `ollama show` для выбранной модели. Обычный `/health` ML доступен независимо от загрузки. Для первой установки выполните [последовательность из README](../../README.md#первая-установка-с-пустой-базой).

## Ежедневные операции

| Цель | Команда |
| --- | --- |
| Запустить существующие контейнеры | `docker compose up -d` |
| Посмотреть состояние | `docker compose ps -a` |
| Пересобрать интерфейс после изменения исходников | `docker compose up -d --build frontend` |
| Пересобрать сервис документов | `docker compose up -d --build doc-service` |
| Смотреть журнал Backend | `docker compose logs -f --tail 100 backend` |
| Проверить модели | `docker compose exec ollama ollama list` |
| Остановить контейнеры | `docker compose stop` |

Перед обновлением Backend проверьте [миграции](../development/migrations.md). При обновлении нескольких компонентов после миграций используйте `docker compose up -d --build`. Изменения исходников внутри собранного образа требуют пересборки. Обычный перезапуск не пересобирает приложение.

## Подключение к PostgreSQL

В pgAdmin или DBeaver создайте подключение PostgreSQL к `localhost` на порту `5432`. Имя БД, пользователь и пароль задаются при инициализации тома через `POSTGRES_DB`, `POSTGRES_USER` и `POSTGRES_PASSWORD`. Чтобы посмотреть список таблиц без графического клиента, выполните команды ниже.

```powershell
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'
```

Изменение переменной пароля в `.env` само по себе не меняет пароль в существующей базе. Не пересоздавайте том для устранения ошибки входа.

## Границы установки

[Compose](../../docker-compose.yml) публикует порты всех сервисов на хосте. Это конфигурация для разработки. Перед доступом извне отдельно настройте ограничения сети и доступ к файлам.

Compose хранит PostgreSQL в `db_data`, файлы проектов в `backend_storage`, модели в `ollama_data`. Docker добавляет к именам томов префикс проекта. Узнать полные имена можно командой `docker volume ls`.

Команда `docker compose down` без `-v` сохраняет данные. `docker compose down -v` удаляет тома, включая PostgreSQL, файлы проектов и модели. Для повседневной остановки достаточно `stop`.
