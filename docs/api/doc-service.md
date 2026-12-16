# Внутренний API Document Service

[API](README.md) · [Swagger UI](http://localhost:8000/docs) · [Клиент Backend](../../backend/app/services/doc_service_client.py) · [Обработчики](../../doc-service/app/api/document_api.py)

## Экспорт из редактора

`POST /documents/assemble-from-draft` принимает JSON с полями `project_id` и `draft`. Идентификаторы верхнего уровня и внутри черновика должны совпадать. [Пример черновика](../specifications/document-draft.md) показывает структуру данных.

Backend создаёт ID операции, заменяет идентификатор в копии черновика и передаёт используемые изображения в `data_base64`. Возвращается бинарный DOCX. При ошибке содержимого обработчик может вернуть 422. Для PDF следующий запрос — `GET /documents/download-pdf/{project_id}` с тем же ID операции.

## Обработка загруженного файла

| Метод и путь | Назначение |
| --- | --- |
| `GET /documents/health` | Доступность сервиса |
| `POST /documents/extract` | Форма `file` и опциональный `project_id`. Извлечение текста, таблиц и изображений |
| `POST /documents/apply_ml_changes` | JSON с `project_id` и `title_page`. Допустимы `topic`, `ml_response`, `uploaded_images` |
| `GET /documents/info/{project_id}` | Сведения о файлах проекта |
| `GET /documents/download/{project_id}` | Получение DOCX |
| `GET /documents/download-pdf/{project_id}` | Преобразование и получение PDF |

Для обработки передавайте один идентификатор от извлечения до скачивания. Пример тела `apply_ml_changes` после извлечения файла приведён ниже.

```json
{
  "project_id": "<project_id>",
  "topic": "Исследование линз",
  "title_page": {
    "faculty": "Физический факультет",
    "department": "Кафедра оптики",
    "student_group": "Ф-21",
    "student_name": "Иванова А. И.",
    "reviewer_name": "Петров П. П.",
    "discipline": "Физика",
    "lab_number": "2",
    "lab_title": "Исследование линз"
  }
}
```

## Дополнительные методы интеграции

- `POST /documents/extract-and-analyze` — форма с `file` и строкой JSON в `form_data`.
- `POST /documents/apply-ml-changes-from-storage` — форма с `project_id` для обработки сохранённых данных.
- `GET /documents/debug-ml-payload/{project_id}` — диагностика данных, передаваемых в ML. Используйте тестовые документы.
