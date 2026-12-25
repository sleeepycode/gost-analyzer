# Непрерывная проверка

[Документация](../README.md) · [Docker](docker.md) · [Тестирование](../development/testing.md)

Проверки запускаются в GitHub Actions из [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml). Локальная сборка ML-образа на медленном канале может занимать несколько часов: тяжёлые пакеты скачиваются внутри Docker. Для проверки Dockerfile и слоёв используйте workflow, а не повторную полную пересборку на компьютере.

## Что проверяется

| Задача | Команда в CI |
| --- | --- |
| Backend | `pytest tests -q` на SQLite во временных каталогах |
| Document Service | `pytest tests -q` |
| ML Service | `pytest tests -q` с зависимостями юнит-тестов |
| Frontend | `npm ci` и `npm run build` |
| Compose | `docker compose config --quiet` |
| Образы | сборка Backend, Document Service, ML Service и Frontend |

Сборка образов кэширует слои через GitHub Actions cache (`type=gha`). Повторный запуск переиспользует неизменившиеся слои, включая установку зависимостей ML.

## Когда смотреть результат

Workflow стартует при push в рабочие ветки и при pull request в `dev` или `main`. Статус виден во вкладке Actions репозитория и в проверках pull request. Красный статус означает, что соответствующая задача не прошла: откройте журнал этой задачи, а не общий список.

Локальный запуск приложения по-прежнему описан в [Docker Compose](docker.md). CI не поднимает Ollama и не скачивает модель `qwen2.5:3b`.
