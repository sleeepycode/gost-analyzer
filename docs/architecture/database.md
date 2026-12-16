# Данные и связи

[Архитектура](overview.md) · [Файлы](storage.md) · [Миграции](../development/migrations.md)

В Compose используется PostgreSQL 16, для локальной разработки Backend по умолчанию использует SQLite. Схемой управляет Backend. [Модели SQLAlchemy](../../backend/app/models/) описывают текущее состояние, [ревизии Alembic](../../backend/alembic/versions/) — переходы между версиями.

```mermaid
erDiagram
    users ||--o| user_profiles : "профиль"
    users ||--o{ subjects : "дисциплины"
    users ||--o{ teachers : "преподаватели"
    subjects ||--o{ subject_teachers : "связи"
    teachers ||--o{ subject_teachers : "связи"
    users o|..o{ projects : "владелец"
    users o|..o{ document_tasks : "инициатор"
    projects o|..o{ document_tasks : "обработка"
```

Сплошные линии показывают внешние ключи, пунктирные — связи по строковым идентификаторам без ограничения FK в модели. Для проектов и задач встречаются старые записи без владельца.

## Аккаунты и справочники

| Таблица | Ключи и обязательные поля | Остальные данные |
| --- | --- | --- |
| `users` | `id`, уникальный индекс `email`, `password_hash`, `role`, `created_at` | `display_name`. Базовая роль — `student` |
| `user_profiles` | `user_id` одновременно PK и FK на `users.id`, `report_settings` JSON | `first_name`, `last_name`, `middle_name`, `avatar_url`, `university`, `faculty`, `department`, `study_program`, `course`, `student_group`, `city` |
| `teachers` | `id`, индексированный FK `user_id`, `full_name` | `position`, `department` |
| `subjects` | `id`, индексированный FK `user_id`, `name` | Список преподавателей формируется по таблице связей |
| `subject_teachers` | Составной PK из двух FK `subject_id` и `teacher_id` | Одна пара встречается один раз |

Для этих внешних ключей задано `ON DELETE CASCADE`. Удаление преподавателя убирает связи, а дисциплины сохраняются. Проверка принадлежности обеих сторон связи одному пользователю выполняется в [API](../../backend/app/api/academic.py). Профиль создаётся при первом сохранении. При чтении без записи API возвращает значения по умолчанию.

## Работа и обработка

| Таблица | Содержимое |
| --- | --- |
| `projects` | Строковый PK `id`, индекс `user_id`, `status`, `source_type`, необязательные `source_filename` и `source_path`, `metadata_path`, JSON `payload`, `created_at`, `updated_at` |
| `document_tasks` | Строковый PK `id`, индексы `user_id` и `project_id`, `status`, `original_filename`, `input_path`, необязательные `output_path` и `report_path`, JSON `payload`, `errors` и `warnings`, `created_at`, `updated_at` |

Идентификаторы новых записей генерируются как UUID в строковом представлении. Метки времени моделей задаются по UTC. Источник проекта — `blank` или `docx`. Статусы задачи — `created`, `completed`, `failed`. [Статусы проекта](document-lifecycle.md) ведутся отдельно.

В `projects.payload` поле `display_title` задаёт имя в каталоге, `draft_title` отражает тему черновика. Для старых работ каталог ищет тему в файлах проекта. Изменение имени в списке не меняет содержимое документа. Удаление проекта и его задач выполняет [обработчик Backend](../../backend/app/api/projects.py).
