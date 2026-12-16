# Авторизация

[API](README.md) · [Обработчики](../../backend/app/api/auth.py) · [Схемы](../../backend/app/schemas/auth.py)

| Метод | Данные | Результат |
| --- | --- | --- |
| `POST /auth/register` | JSON с `email`, `password` и необязательным `display_name` | Новый аккаунт и токен. Повторный email возвращает 400 |
| `POST /auth/login` | JSON с `email` и `password` | Аккаунт и токен, неверные данные возвращают 401 |
| `GET /auth/me` | Bearer-токен | `user_id`, `email`, `display_name` |

Для регистрации допустима длина пароля от 6 до 128 символов и отображаемого имени до 120 символов. Email приводится к нижнему регистру. Ответ входа и регистрации содержит также `access_token` и `token_type`.

## Пример входа в PowerShell

Используйте существующую тестовую учётную запись. В окне ввода укажите email как имя пользователя. Заголовок `$headers` и идентификатор `$account.user_id` пригодятся в [примерах проектов](projects.md).

```powershell
$api = 'http://localhost:8002'
$credentials = Get-Credential -Message 'Введите email и пароль тестового аккаунта'
$body = @{
    email = $credentials.UserName
    password = $credentials.GetNetworkCredential().Password
} | ConvertTo-Json
$account = Invoke-RestMethod -Method Post -Uri "$api/auth/login" -ContentType 'application/json; charset=utf-8' -Body $body
$headers = @{ Authorization = "Bearer $($account.access_token)" }
Invoke-RestMethod -Uri "$api/auth/me" -Headers $headers
```

JWT по умолчанию действует 10 080 минут. Срок и ключ задаёт [конфигурация Backend](../../backend/app/core/config.py). Не включайте токены в URL, логи и снимки экрана.

[Frontend](../../frontend/src/context/AuthContext.tsx) при загрузке проверяет сохранённую сессию через `/auth/me`. Выход удаляет локальную сессию. Отдельных методов обновления и отзыва токена в этом API нет.
