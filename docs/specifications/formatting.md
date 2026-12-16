# Оформление отчёта Word

[Пример черновика](document-draft.md) · [Правила сборки](../../doc-service/app/services/word_layout.py) · [Автозаполнение](../../frontend/src/lib/reportAutofill.ts)

Таблица описывает поля `draft.settings` для экспорта из редактора. Размер страницы A4, 210 × 297 мм. При отсутствии параметров шрифта и полей сборщик использует настройки Document Service.

| Поле | Допустимые значения |
| --- | --- |
| `fontFamily` | Times New Roman, Arial, Calibri |
| `fontSizePt` | 10, 12, 14, 16, 18, 20 или 24 пт |
| `lineSpacing` | Межстрочный интервал от 1 до 3 |
| `firstLineIndentCm` | Отступ первой строки от 0 до 5 см |
| `pageMargins` | `left`, `right`, `top`, `bottom` от 10 до 40 мм каждое |
| `workType` | `laboratory`, `practical` или `coursework` |
| `titlePage`, `tableOfContents` | Логические флаги титульного листа и оглавления |
| `university`, `city`, `studyProgram`, `course` | Вуз, город, направление и курс от 1 до 8 |

`title_page` содержит реквизиты, в том числе `lab_title`, `student_name` и `reviewer_name`. Флаг `titlePage` управляет выводом этих данных. Для сверки результата используйте [предпросмотр PDF](../user-guide/export.md).
