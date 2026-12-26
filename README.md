<div align="center">

# Оформлятор

**Учебные отчёты с локальной проверкой текста и экспортом в Word и PDF**

[![CI](https://github.com/sleeepycode/gost-analyzer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sleeepycode/gost-analyzer/actions/workflows/ci.yml)
[![ГОСТ 7.32-2017](https://img.shields.io/badge/ГОСТ-7.32--2017-6946D9)](docs/gost-check.md)

[Быстрый запуск](#быстрый-запуск) · [Первый отчёт](#первый-отчёт) · [Демонстрация](docs/demo.md) · [Документация](docs/README.md)

<img src="docs/assets/screenshots/home.png" width="640" alt="Главная страница Оформлятора в тёмной теме. Создание отчёта, история и загрузка DOCX.">

</div>

Создайте лабораторную, практическую или курсовую работу в браузере либо загрузите DOCX. Оформлятор подставит данные из профиля, поможет проверить текст и подготовит файлы для сдачи.

## Первый отчёт

1. **Выберите исходник.** Нажмите «Начать генерировать отчёт», затем «Загрузить DOCX и оформить». Для работы с нуля введите название и выберите «Создать в редакторе».
2. **Заполните реквизиты.** Данные студента, преподавателей и дисциплины можно заранее сохранить в личном кабинете.
3. **Проверьте текст.** Нажмите «Проверить с ИИ». Локальная модель Ollama предлагает исправления и черновики разделов. Отредактируйте предложения и отметьте только нужные. Исходный DOCX сохраняется.
4. **Скачайте результат.** Проверьте разрывы страниц, формулы и подписи в предпросмотре. Сохраните DOCX для редактирования и PDF для сдачи. Вернуться к проекту можно через историю отчётов.

Профиль оформления ориентирован на ГОСТ 7.32-2017. Перед сдачей сверьте титульный лист и состав разделов с требованиями кафедры. [Что проверяется автоматически](docs/gost-check.md) · [Руководство со скриншотами](docs/user-guide/README.md)

## Быстрый запуск

| Вариант | Что потребуется | Интерфейс |
| --- | --- | --- |
| [Docker Compose](#первая-установка-с-пустой-базой) | Git, Docker с Linux-контейнерами и Compose v2 с поддержкой `--wait` | [localhost:3000](http://localhost:3000/) |
| [Без Docker на Windows](docs/development/local-setup.md#запуск-всего-приложения) | Python 3.12, Node.js, LibreOffice для PDF, Ollama для ИИ | [127.0.0.1:3100](http://127.0.0.1:3100/) |

Команды ниже рассчитаны на PowerShell. Выберите один вариант запуска. Оба используют порт 11434 для Ollama.

```powershell
git clone --branch main https://github.com/sleeepycode/gost-analyzer.git
Set-Location gost-analyzer
```

### Первая установка с пустой базой

Если у вас уже есть данные, перейдите к [обновлению базы](docs/README.md#обновление-базы-данных). Для новой установки создайте файл настроек в корне проекта.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

В `.env` замените `POSTGRES_PASSWORD` и `AUTH_SECRET_KEY` разными случайными строками. Для пароля базы используйте буквы и цифры, чтобы его можно было включить в URL. Прокси по умолчанию отключён. [Все параметры](docs/deployment/environment.md)

Проверьте конфигурацию и подготовьте базу. Дождитесь успешного завершения каждой команды.

```powershell
docker compose config --quiet
docker compose up -d --wait db
docker compose build backend
docker compose run --rm --no-deps backend alembic upgrade head
docker compose up -d --build
docker compose ps
```

Откройте [Оформлятор](http://localhost:3000/). [Проверка сервисов](http://localhost:3000/health) и [состояние ИИ](http://localhost:3000/health/ai) доступны отдельно.

При первом запуске ML-сервис запрашивает у Ollama модель `qwen2.5:3b`. Для скачивания нужен интернет. Модель хранится в томе `ollama_data`. Пока она загружается, можно работать в редакторе и экспортировать документы.

### Повторный запуск и обновление

| Задача | Команда из корня репозитория |
| --- | --- |
| Запустить установленные сервисы | `docker compose up -d` |
| Посмотреть последние ошибки | `docker compose logs --tail 80 backend doc-service ml-service` |
| Проверить установленные модели | `docker compose exec ollama ollama list` |
| Остановить с сохранением данных | `docker compose stop` |

Перед обновлением сохраните копию базы и файлов проектов. [Миграции](docs/README.md#обновление-базы-данных) · [Диагностика](docs/deployment/troubleshooting.md)

## Архитектура

```mermaid
flowchart LR
    UI["React · Tiptap"] --> API["FastAPI"]
    API --> DB[("PostgreSQL / SQLite")]
    API --> Files[("Файлы проектов")]
    API -->|Сборка и экспорт| Doc["python-docx · LibreOffice"]
    API -->|Проверка текста| ML["ML Service"]
    Doc -->|Структура DOCX| ML
    ML --> AI["Ollama"]
```

| Сервис | Назначение | API в Docker |
| --- | --- | --- |
| [Frontend](frontend/) | Редактор, мастер загрузки, профиль и история | [Приложение](http://localhost:3000/) |
| [Backend](backend/) | Авторизация, проекты, версии и управление обработкой | [Swagger](http://localhost:8002/docs) |
| [Document Service](doc-service/) | Разбор DOCX, оформление и конвертация в PDF | [Swagger](http://localhost:8000/docs) |
| [ML Service](ml-service/) | Анализ текста, словарная проверка и работа с Ollama | [Swagger](http://localhost:8001/docs) |

## Документация и разработка

- [Сценарий демонстрации](docs/demo.md) · [Пользовательское руководство](docs/user-guide/README.md)
- [Устройство приложения](docs/architecture/overview.md) · [API](docs/api/README.md) · [Docker](docs/deployment/docker.md)
- [Как запустить тесты](qa/README.md) · [Протоколы и ограничения](qa/REPORT.md) · [История изменений](CHANGELOG.md)

Стабильная ветка — `main`. Для разработки создайте ветку от актуальной `dev` и откройте Pull Request в `dev`. [Правила участия](CONTRIBUTING.md)

## Команда

| Участник | Роль | Зона ответственности |
|---|---|---|
| Сидельников | Team Lead / Backend / ML | Архитектура, основной Backend, ML/LLM, интеграция сервисов |
| Федоров | Backend / Doc Service | Работа с DOCX, применение ГОСТ-правил, титульный лист, сборка документа |
| Приказчиков | Frontend | Интерфейс приложения и интеграция с Backend API |
| Чеботаренко | DevOps | Docker, Docker Compose, окружение, CI/CD, health checks |
| Лазарев | QA | Тестирование, тест-кейсы, проверка документов, фиксация ошибок |
