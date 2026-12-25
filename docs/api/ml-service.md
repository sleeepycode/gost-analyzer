# Внутренний API ML Service

[API](README.md) · [Swagger UI](http://localhost:8001/docs) · [Схемы запросов](../../ml-service/app/main.py)

| Метод и путь | Вход |
| --- | --- |
| `GET /health` | Проверка HTTP-сервиса |
| `POST /analyze` | `document_text`, `topic`, необязательные `project_id`, `image_paths`, `image_urls` и `images` |
| `POST /analyze-structure` | `document_text`, опционально `topic` |
| `POST /ocr` | `image_path` |
| `POST /classify-image` | `image_path` |
| `POST /generate-caption` | `image_type`, необязательные `ocr_text` и `topic` |

Тела POST передаются в JSON. Пример запроса к `/analyze` без вложений подходит для проверки обмена данными.

```json
{
  "project_id": "sample",
  "document_text": "Введение\nЦель работы — измерить фокусное расстояние.\nЗаключение",
  "topic": "Оптика",
  "images": []
}
```

При передаче изображений у объекта `images[]` обязательное поле `path`. Также можно передать `image_id` и `source`. Пути из `image_paths` должны быть доступны самому ML Service.

Для приватных иллюстраций Backend передаёт файл через `POST /analyze-upload` в формате multipart с полями `file`, `project_id`, `topic` и `document_text`. ML обрабатывает PNG или JPEG до 12 МБ во временном каталоге и удаляет копию по окончании анализа.

В ответе анализа проверяйте `success` и `errors`. Для разбора результата используйте `summary`, `report`, `images`, `content_suggestions` и `meta`. Результат анализа зависит от доступной модели и [режима OCR](../../ml-service/docs/ocr-fallback.md). Проверяйте фактическое использование AI по ответу и журналу сервиса.
