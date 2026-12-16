# Жизненный цикл документа

[Архитектура](overview.md) · [API проектов](../api/projects.md)

## Создание в редакторе

```mermaid
sequenceDiagram
    actor U as Пользователь
    participant F as Frontend
    participant B as Backend
    participant D as Document Service
    U->>F: Создать отчёт
    F->>B: Профиль, дисциплины и преподаватели
    F->>B: POST /projects
    B-->>F: project_id
    F->>B: GET черновика
    F->>B: PUT версии 1 с данными профиля
    loop Сохранение изменений
        F->>B: PUT черновика с текущей версией
        B-->>F: Новая версия или конфликт 409
    end
    U->>F: Экспорт
    F->>B: POST экспорта сохранённой версии
    B->>D: POST /documents/assemble-from-draft
    D-->>B: DOCX
    opt Для PDF
        B->>D: GET /documents/download-pdf/{id}
        D-->>B: PDF
    end
    B-->>F: Файл
```

Для сборки Backend создаёт отдельный идентификатор экспорта. Исходный проект сохраняет свой ID. Если во время рендера пользователь сохранил новую версию, экспорт предыдущей версии не переводит новую в статус «Готов».

## Обработка файла

```mermaid
flowchart TD
    Upload["Загрузка DOCX"] --> Extract["Извлечение для предпросмотра"]
    Extract --> Form["Ввод реквизитов"]
    Form --> Images["Изображения и подсказки"]
    Images --> Process["Обработка проекта"]
    Process --> Check{"Проверка исходника"}
    Check -->|Пройдена| Build["Извлечение и сборка в Document Service"]
    Check -->|Ошибка| Review["Проверка замечаний"]
    Build --> Files["Результаты DOCX и PDF"]
    Files --> Download["Скачивание"]
```

Мастер вызывает `POST /tasks/extract` для предпросмотра текста. При обработке `POST /projects/{project_id}/process` запускает [пайплайн задачи](../../backend/app/services/task_pipeline.py). Этапы, доступные в интерфейсе, описаны в [руководстве по загрузке](../user-guide/document-upload.md).

## Статусы проекта

| Статус | Когда встречается |
| --- | --- |
| `draft` | Новый отчёт или сохранённые после экспорта изменения |
| `uploaded` | Исходный файл загружен |
| `processing` | Запущена обработка |
| `analyzing` | Выполняется анализ |
| `ready` | Завершилась обработка, анализ или экспорт актуального черновика |
| `error` | Возникла ошибка обработки |

Выбирайте способ открытия по `source_type` и статусу вместе. Статус `ready` сам по себе не гарантирует наличие файла задачи для `/download`. Для работ из редактора используется `/export`.
