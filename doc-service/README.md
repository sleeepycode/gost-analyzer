# Document Service

[Запуск всех сервисов](../README.md#быстрый-запуск) · [API](../docs/api/doc-service.md) · [Проверки](../docs/development/testing.md)

FastAPI и python-docx обслуживают два сценария.

- При экспорте из редактора `/documents/assemble-from-draft` принимает [черновик](../docs/specifications/document-draft.md) и возвращает редактируемый Word. Для PDF нужен конвертер. В [Dockerfile](Dockerfile) установлен LibreOffice.
- Для готового DOCX Backend вызывает `/documents/extract`, передаёт результаты обработки в `/documents/apply_ml_changes` и получает документ через `/documents/download/{project_id}`.

Для диагностики проверьте [параметры оформления](../docs/specifications/formatting.md) и [хранилище](../docs/architecture/storage.md).

## Запуск из каталога doc-service

После [подготовки окружения](../docs/development/local-setup.md) выполните команду в PowerShell.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Проверьте [состояние сервиса](http://127.0.0.1:8000/documents/health) и [Swagger UI](http://127.0.0.1:8000/docs).
