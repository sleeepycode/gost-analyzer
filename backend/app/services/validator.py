"""Проверка входного DOCX перед отправкой в doc-service (без правки файла)."""

import re
from docx import Document


def _collect_text_parts(doc: Document) -> list[str]:
    parts: list[str] = []
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                text = cell.text.strip()
                if text:
                    parts.append(text)
    return parts


def extract_metrics(source_path: str) -> dict:
    doc = Document(source_path)
    text_parts = _collect_text_parts(doc)
    full_text = "\n".join(text_parts)

    images_count = 0
    for rel in doc.part._rels.values():
        target_ref = getattr(rel, "target_ref", "") or ""
        if "image" in target_ref:
            images_count += 1

    return {
        "text_length": len(full_text),
        "tables_count": len(doc.tables),
        "images_count": images_count,
        "paragraph_count": len(text_parts),
    }


def _is_content_valid(metrics: dict) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if metrics["text_length"] == 0:
        errors.append(
            "В файле обязателен текст. Допускаются также таблицы, изображения и другие элементы."
        )
    return len(errors) == 0, errors


def gost_checks(path):
    """Non-blocking checks on the final copy, after selected edits."""
    doc = Document(path)
    lines = [p.text.strip().casefold() for p in doc.paragraphs]
    titles = {re.sub(r'^\d+(?:\.\d+)*\.?\s+', '', line).rstrip('.') for line in lines}
    missing = [name for name in ('реферат', 'введение', 'заключение', 'список использованных источников')
               if name not in titles]
    if missing:
        yield 'Для отчёта о НИР проверьте названия и наличие разделов — ' + ', '.join(missing) + '.'
    if 'содержание' not in titles:
        yield 'Если в итоговом отчёте о НИР больше 10 страниц, добавьте содержание с номерами страниц.'
    for label, count in [('таблица', len(doc.tables)), ('рисунок', len(doc.inline_shapes))]:
        labels = [line for line in lines if re.match(rf'^{label}\s+(?:[а-яa-z]\.)?\d+', line)]
        if len(labels) < count:
            yield f'Проверьте подписи «{label.capitalize()}» и ссылки в тексте. Объектов {count}, подписей {len(labels)}.'
    if doc.tables:
        yield 'Если таблица перенесена на другую страницу, проверьте надпись «Продолжение таблицы» с её номером.'
    if doc.element.xpath('//m:oMath') and not any(re.match(r'^где\s', s) for s in lines):
        yield 'Проверьте пояснения к формулам. Начните со слова «где» без двоеточия, каждый символ поясните с новой строки.'


def validate_source_document(source_path: str) -> dict:
    metrics = extract_metrics(source_path)
    errors: list[str] = []
    warnings: list[str] = []

    valid, content_errors = _is_content_valid(metrics)
    errors.extend(content_errors)

    if metrics["paragraph_count"] < 3 and metrics["text_length"] > 0:
        warnings.append("Документ содержит очень мало текста, проверьте корректность входного файла.")

    return {
        "is_valid": valid and len(errors) == 0,
        "metrics": metrics,
        "errors": errors,
        "warnings": warnings,
    }
