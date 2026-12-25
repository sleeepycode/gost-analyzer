# Сервисы, порты и проверки

[Архитектура](overview.md) · [Переменные окружения](../deployment/environment.md)

| Сервис Compose | С компьютера | В сети Compose | Проверка |
| --- | --- | --- | --- |
| `frontend` | [localhost:3000](http://localhost:3000/) | `frontend:80` | `GET /` |
| `backend` | [localhost:8002](http://localhost:8002/docs) | `backend:8002` | `GET /health` |
| `doc-service` | [localhost:8000](http://localhost:8000/docs) | `doc-service:8000` | `GET /documents/health` |
| `ml-service` | [localhost:8001](http://localhost:8001/docs) | `ml-service:8001` | `GET /health` |
| `db` | `localhost:5432` | `db:5432` | `pg_isready` |
| `ollama` | `localhost:11434` | `ollama:11434` | `ollama list` |

[Compose](../../docker-compose.yml) запускает PostgreSQL и Ollama независимо. ML ждёт Ollama, Document Service ждёт ML, Backend ждёт БД и оба прикладных сервиса. Frontend ждёт Backend.

Внутри контейнера `localhost` указывает на этот же контейнер. Для обращения к Backend из другого контейнера используйте `http://backend:8002`. Для запуска всех процессов непосредственно на компьютере используйте `http://127.0.0.1:8002`.

## Прокси браузера

[nginx](../../frontend/nginx.conf) и [Vite](../../frontend/vite.config.ts) передают запросы к `/health`, `/auth`, `/users`, `/projects`, `/tasks` и `/storage` на Backend. Из файлового хранилища Backend публично доступны только аватары в `/storage/avatars/`. Иллюстрации редактор получает через API проектов с авторизацией. Если задан `VITE_API_BASE_URL`, клиент использует указанный адрес. При отдельном домене проверьте `CORS_ORIGINS`.

## Проверка готовности

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8002/health | ConvertTo-Json -Depth 6
docker compose exec ollama ollama list
```

У Backend проверяйте `integrations_ok` и объект `integrations`. Ответ HTTP 200 возможен и при недоступном внешнем сервисе. У Ollama команда проверки может успешно вернуть пустой список моделей.
