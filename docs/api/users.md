# Профиль и учебные справочники

[API](README.md) · [Вход](authentication.md) · [Настройки отчёта](../specifications/formatting.md)

Все маршруты ниже требуют Bearer-токен. Сервер определяет владельца по токену. Передавать `user_id` в теле обновления не нужно.

## Профиль

`GET /users/me/profile` возвращает профиль, включая значения по умолчанию для нового пользователя. `PATCH /users/me/profile` меняет только переданные поля и возвращает обновлённый профиль.

```json
{
  "first_name": "Анна",
  "last_name": "Иванова",
  "student_group": "ИТ-24",
  "course": 2,
  "report_settings": {
    "name_format": "initials",
    "work_type": "practical",
    "page_margins": { "left": 25 }
  }
}
```

Остальные поля страницы и настройки сохраняются. Чтобы очистить необязательное текстовое поле, передайте `null`. Email доступен для чтения. Курс — целое число от 1 до 8. Аватар задаётся HTTP(S)-ссылкой. Точные ограничения приведены в [схеме профиля](../../backend/app/schemas/user_profile.py).

## Справочники

| Метод | Преподаватели | Дисциплины |
| --- | --- | --- |
| GET | `/users/me/teachers` | `/users/me/subjects` |
| POST | `/users/me/teachers` | `/users/me/subjects` |
| PATCH | `/users/me/teachers/{teacher_id}` | `/users/me/subjects/{subject_id}` |
| DELETE | `/users/me/teachers/{teacher_id}` | `/users/me/subjects/{subject_id}` |

1. Создайте преподавателя. Ответ 201 содержит его `id`.

   ```json
   { "full_name": "Петров П. П.", "position": "Доцент", "department": "Кафедра физики" }
   ```

2. Передайте полученный идентификатор при создании дисциплины.

   ```json
   { "name": "Физика", "teacher_ids": ["<teacher_id>"] }
   ```

3. Для замены связей отправьте новый список `teacher_ids` через PATCH. Пропущенное поле сохраняет связи, `[]` удаляет их все, `null` вызывает 422. Допустимо до 100 элементов.
4. Удаление возвращает 204 без тела. Связанные записи другого справочника остаются. Чужой или отсутствующий идентификатор возвращает 404.

[Схемы справочников](../../backend/app/schemas/academic.py) · [Обработчики](../../backend/app/api/academic.py)
