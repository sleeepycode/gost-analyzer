# Frontend

[Пользовательское руководство](../docs/user-guide/README.md) · [Контракт Backend](../docs/api/README.md) · [Разработка](../docs/development/local-setup.md)

Интерфейс использует React, TypeScript, Tailwind CSS и Tiptap. Для локального запуска подготовьте Backend на порту 8002. Из каталога `frontend` выполните команды с Node.js 20 и npm.

```powershell
npm ci
npm run dev
```

Откройте [приложение](http://localhost:3000/). Оставьте `VITE_API_BASE_URL` пустым для [прокси Vite](vite.config.ts). Сборка `npm run build` создаёт каталог `dist`. В контейнере статику раздаёт nginx.

| Маршрут | Назначение |
| --- | --- |
| `/login`, `/` | Вход и каталог проектов |
| `/profile` | Профиль, справочники и оформление |
| `/project/new/blank` | [Создание отчёта](src/components/CreateReport.tsx) с [автозаполнением](src/lib/reportAutofill.ts) |
| `/project/:projectId/edit` | [Редактор](src/components/ReportEditor.tsx) и [сохранение](src/lib/draftSession.ts) |
| `/project/new`, `/project/:projectId/resume` | Загрузка DOCX и продолжение обработки |
| `/project/:projectId` | Страница проекта |
