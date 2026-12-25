# Формат черновика

[API проектов](../api/projects.md) · [Схема Document Service](../../doc-service/app/schemas/draft.py) · [Оформление](formatting.md)

## Пример сборки

Тело запроса `POST /documents/assemble-from-draft` для отдельной проверки Document Service. Для повторного запуска используйте новый идентификатор в обоих местах.

```json
{
  "project_id": "sample",
  "draft": {
    "schema_version": 1,
    "version": 1,
    "source_type": "blank",
    "project_id": "sample",
    "title_page": {"lab_title": "Оптика"},
    "sections": [
      {
        "id": "s1",
        "title": "Введение",
        "blocks": [{"id": "p1", "type": "paragraph", "text": "Исследуем свойства линзы."}]
      }
    ],
    "settings": {"titlePage": true, "workType": "practical", "city": "Казань", "university": "Учебный вуз"}
  }
}
```

## Сохранение и экспорт

1. [Форма создания](../../frontend/src/components/CreateReport.tsx) получает данные профиля и справочников. [Правила автозаполнения](../../frontend/src/lib/reportAutofill.ts) переносят выбранные данные в черновик.
2. [Редактор](../../frontend/src/components/ReportEditor.tsx) хранит текст по разделам. Содержимое Tiptap находится в `settings.richSections`. Поле `version` меняется при сохранении, а `schema_version` обозначает версию формата данных.
3. [Механизм сохранения](../../frontend/src/lib/draftSession.ts) отправляет изменения на сервер. Если серверная версия уже изменилась, редактор останавливает автосохранение. Скачайте местную копию JSON перед открытием серверной версии, если хотите сохранить свои правки.
4. Перед экспортом редактор сохраняет последние изменения. [Backend](../../backend/app/services/document_export.py) передаёт сохранённую версию в Document Service через `POST /documents/assemble-from-draft`. Для PDF он дополнительно запрашивает преобразованный файл.
5. [Сборщик Word](../../doc-service/app/services/word_report.py) формирует редактируемый документ. [Правила оформления](../../doc-service/app/services/word_layout.py) определяют стили, поля, титульный лист и нумерацию. Год берётся из конфигурации Document Service.

После экспорта актуальной версии отчёт получает статус «Готов». Следующее сохранение изменений в редакторе возвращает статус «Черновик».

Для `PUT /projects/{project_id}/draft` передайте текущую `version` и полный `draft` из ответа GET. При 409 прочитайте свежую версию перед повтором. При экспорте Backend подставляет идентификатор операции в копию данных.

## Содержимое раздела

Для каждого `sections[].id` сборщик проверяет `settings.richSections`. Если раздел содержит документ Tiptap, правки только в `blocks` могут не попасть в Word. При отсутствии расширенного содержимого используются блоки `paragraph`, `heading`, `table`, `image` и `page_break`. Строки таблицы задаются массивом `rows`, ссылка на изображение — `image_id`. Список источников хранится в `bibliography`.

## Рисунки, формулы и ссылки

- В `figureBlock.attrs` поле `widthMm` задаёт ширину от 10 до 190 мм. По умолчанию используется 120 мм. При экспорте учитываются доступная ширина и предельная высота 180 мм. Редактор запрашивает изображение по `/projects/{project_id}/images/{filename}` с Bearer-токеном владельца и освобождает локальный URL после закрытия.
- Строчный узел `equation` хранит выражение в `attrs.latex` (до 1000 символов). Для DOCX конвертер переводит LaTeX в MathML и затем в OMML.
- Узел `crossReference` хранит `attrs.target`. Для рисунка ключ составляется из `figure:` и `imageId`, для таблицы из `table:` и `referenceId`. Для старых таблиц используется `table:{section_id}:{позиция}` с отсчётом от нуля.
- Список `bibliography` хранит описания. Массив `settings.sourceIds` в том же порядке содержит идентификаторы для `source:{id}`. Пока идентификаторов нет, используется `legacy-{позиция}`.
- При сборке DOCX ссылки разрешаются после создания всех закладок. Удалённая цель вызывает ошибку. Для сохранения формул и ссылок передавайте полное содержимое `settings.richSections`.
