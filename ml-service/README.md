# ML Service

[Запуск всех сервисов](../README.md#быстрый-запуск) · [API](../docs/api/ml-service.md) · [Проверки](../docs/development/testing.md)

FastAPI предоставляет анализ структуры, распознавание текста и генерацию подписей. Модель `qwen2.5:3b` запускается через Ollama на порту 11434. Инструкции по загрузке модели есть в [быстром запуске](../README.md#быстрый-запуск).

## Установка на CPU

Для повторения порядка из [Dockerfile](Dockerfile) в новом окружении установите CPU-сборку перед остальными зависимостями.

```powershell
.\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

В стандартном Compose анализ документа пропускает OCR. См. [режимы распознавания](docs/ocr-fallback.md). Проверяйте формат данных через `python test_payload.py`, а связь с моделью через `python test_ollama.py` в активном окружении.

## Запуск из каталога ml-service

После [подготовки окружения](../docs/development/local-setup.md) выполните команду в PowerShell.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Проверьте [состояние сервиса](http://127.0.0.1:8001/health) и [Swagger UI](http://127.0.0.1:8001/docs).
