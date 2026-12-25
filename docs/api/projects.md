# Проекты

[API](README.md) · [Схемы](../../backend/app/schemas/project.py) · [Обработчики](../../backend/app/api/projects.py)

Все маршруты требуют [Bearer-токен](authentication.md). В примерах `{project_id}` обозначает идентификатор, возвращённый сервером. Если требуется `user_id`, он должен совпадать с владельцем токена.

## Каталог

| Метод и путь | Параметры и результат |
| --- | --- |
| `GET /projects` | Объект `items`, `total`, `limit`, `offset`. Элемент содержит `project_id`, `title`, `user_id`, `status`, `source_type`, `source_filename` и даты |
| `GET /projects/{project_id}` | Статус, источник, владелец, имя файла и даты. Поле `title` есть в каталоге |
| `PATCH /projects/{project_id}` | JSON `{"title":"Оптика"}`. Название после удаления крайних пробелов от 1 до 255 символов |
| `DELETE /projects/{project_id}` | Удаляет проект, задачи и файлы. Во время обработки или анализа возвращает 409 |

Параметры списка можно сочетать. По умолчанию выдаются 20 записей в порядке последних изменений.

| Параметр | Значения |
| --- | --- |
| `q` | До 255 символов, поиск без учёта регистра по названию и исходному файлу |
| `status` | `draft`, `uploaded`, `processing`, `analyzing`, `ready`, `error` |
| `source_type` | `blank` или `docx` |
| `sort` | `updated_at`, `created_at` или `title` |
| `order` | `asc` или `desc` |
| `limit`, `offset` | Размер от 1 до 100, смещение от 0 |

## Работа с черновиком

| Метод и путь | Запрос |
| --- | --- |
| `POST /projects` | JSON с `user_id` и необязательным `title`. Ответ 201 содержит `project_id` |
| `GET /projects/{project_id}/draft` | Query `user_id`. Возвращает `version` и `draft` |
| `PUT /projects/{project_id}/draft` | Query `user_id`, JSON с текущей `version` и полным объектом `draft` |
| `POST /projects/{project_id}/export` | JSON с `version`, `format` (`docx` или `pdf`), необязательным `table_of_contents`. Ответ — файл |

Пример для тестового аккаунта после [входа](authentication.md). Команды создают новый проект, изменяют тему и скачивают DOCX во временный каталог.

```powershell
$uid = $account.user_id
$jsonType = 'application/json; charset=utf-8'
$body = @{ user_id = $uid; title = 'Оптика' } | ConvertTo-Json
$created = Invoke-RestMethod -Method Post -Uri "$api/projects" -Headers $headers -ContentType $jsonType -Body $body
$project = "$api/projects/$($created.project_id)"
$uri = "$project/draft?user_id=$uid"
$current = Invoke-RestMethod -Uri $uri -Headers $headers
$current.draft.title_page.lab_title = 'Преломление света'
$body = @{ version = $current.version; draft = $current.draft } | ConvertTo-Json -Depth 100
$saved = Invoke-RestMethod -Method Put -Uri $uri -Headers $headers -ContentType $jsonType -Body $body
$export = @{ version = $saved.version; format = 'docx' } | ConvertTo-Json
$file = Join-Path $env:TEMP "$($created.project_id).docx"
Invoke-WebRequest -Method Post -Uri "$project/export" -Headers $headers -ContentType $jsonType -Body $export -OutFile $file
```

При конфликте 409 сохраните локальную версию и загрузите свежий черновик. Менять номер версии без сверки содержимого опасно для параллельных правок. См. [формат данных](../specifications/document-draft.md).

## Загрузка и обработка

| Метод и путь | Вход |
| --- | --- |
| `POST /projects/upload` | Форма с `file` DOCX, необязательными `user_id` и `topic` |
| `POST /projects/{project_id}/files` | Форма с `file` PNG/JPEG и `user_id` |
| `GET /projects/{project_id}/images/{filename}` | PNG или JPEG из текущего проекта. Доступ только владельцу по Bearer-токену |
| `GET /projects/{project_id}/suggestions` | Query `user_id` |
| `POST /projects/{project_id}/suggestions/apply` | Query `user_id` и JSON `{"suggestion_ids":["<id>"]}` |
| `POST /projects/{project_id}/analyze` | Query `user_id`, анализ структуры |
| `GET /projects/{project_id}/analysis` | Query `user_id`, сохранённый результат анализа |
| `POST /projects/{project_id}/process` | Форма с `user_id` и реквизитами, опционально `topic` |
| `GET /projects/{project_id}/download` | Query `user_id` и `format=docx` или `format=pdf`, по умолчанию PDF |

Обязательные реквизиты формы обработки — `faculty`, `department`, `student_group`, `lab_title`, `lab_number`, `student_name`, `reviewer_name` и `discipline`. У ответа обработки проверьте `status` и `report` даже при HTTP 200. Результат проверки файла может содержать ошибки. `task_id` связывает ответ с [задачей](tasks.md).
