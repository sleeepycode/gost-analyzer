"""Build a read-only review snapshot and patch only a selected copy of an upload."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re

import httpx
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

from app.services import ml_client
from app.services.document_draft import load_draft
from app.services.project_docx import resolve_primary_project_docx


TITLES = ('Введение', 'Теоретическая часть', 'Практическая часть', 'Заключение')
ALIASES = (
    ('введение', 'цель работы', 'цель лабораторной работы', 'цели и задачи'),
    ('теория', 'теоретические сведения', 'теоретическая часть', 'основные понятия'),
    ('практическая часть', 'ход работы', 'выполнение работы', 'эксперимент', 'результаты измерений'),
    ('заключение', 'вывод', 'выводы', 'выводы по работе'),
    ('литература', 'источники', 'список литературы', 'список использованных источников', 'приложение'),
)


class ReviewRequest(BaseModel):
    topic: str = Field(default='', max_length=500)
    version: int | None = None


class Change(BaseModel):
    target: str = Field(max_length=80)
    original: str = Field(default='', max_length=1800)
    text: str = Field(min_length=1, max_length=3000)


class Selection(BaseModel):
    revision: str
    changes: list[Change] = Field(max_length=9)


def rank(title):
    name = re.sub(r'^\s*[\d.()]+\s*', '', title.casefold()).strip(' .:—\t')
    return next((i for i, labels in enumerate(ALIASES) if name in labels), None)


def editable(p):
    # Replacing a whole run is safe only when there is no other inline content.
    return (len(p.runs) == 1 and p.text == p.runs[0].text
            and all(node.tag in (qn('w:pPr'), qn('w:r')) for node in p._p)
            and all(node.tag in (qn('w:rPr'), qn('w:t')) for node in p.runs[0]._r)
            and rank(p.text) is None and not (p.style and p.style.name.startswith('Heading')))


def word_source(path):
    if not path:
        raise HTTPException(404, 'Исходный DOCX не найден.')
    try:
        data = Path(path).read_bytes()
        return Document(BytesIO(data)), sha256(data).hexdigest()
    except Exception as exc:
        raise HTTPException(422, 'Не удалось прочитать исходный DOCX.') from exc


def word_sections(doc):
    positions = [(k, p) for p in doc.paragraphs if (k := rank(p.text)) is not None]
    headings = {p._p: (k, p) for k, p in positions}
    empty = {}
    seen = set()
    current = None
    for node in doc.element.body:
        if node in headings:
            current, heading = headings[node]
            if current in seen:
                empty.pop(current, None)
            else:
                seen.add(current)
                empty[current] = heading
        elif current in empty and node.tag != qn('w:sectPr'):
            # Only skip blank paragraphs with plain runs. Preserve tables, drawings and fields.
            if (node.tag != qn('w:p') or node.text.strip()
                    or node.xpath('./*[not(self::w:pPr or self::w:r)] | ./w:r/*[not(self::w:rPr or self::w:t)]')):
                empty.pop(current)
    return positions, empty


def math_text(node):
    """Linearize only unambiguous Word math for read-only review."""
    if node.tag == qn('m:t'):
        return node.text or ''
    if node.tag == qn('m:f'):
        kind = node.find('./' + qn('m:fPr') + '/' + qn('m:type'))
        if kind is not None and kind.get(qn('m:val')) == 'noBar':
            raise ValueError
        top, bottom = node.find(qn('m:num')), node.find(qn('m:den'))
        if top is None or bottom is None:
            raise ValueError
        return f'({math_text(top)})/({math_text(bottom)})'
    if node.tag in (qn('m:rPr'), qn('w:rPr'), qn('m:oMathParaPr')):
        return ''
    if node.tag not in (qn('m:oMathPara'), qn('m:oMath'), qn('m:r'), qn('m:num'), qn('m:den')):
        raise ValueError
    return ''.join(math_text(child) for child in node)


def review_text(p):
    if not p._p.xpath('.//m:oMath'):
        return p.text
    parts = []
    for child in p._p:
        if child.tag in (qn('m:oMathPara'), qn('m:oMath')):
            try:
                parts.append(math_text(child))
            except ValueError:
                parts.append('[формула Word]')
        else:
            parts.extend(t.text or '' for t in child.iter(qn('w:t')))
    return ''.join(parts)


def collect(project, request):
    rows, occupied, empty = [], set(), {}
    def add(text, target=None):
        if text and text.strip():
            rows.append((text[:1800], target if len(text) <= 1800 else None))

    if project.source_type == 'blank':
        draft = load_draft(project.id)
        if not draft or request.version != draft.version:
            raise HTTPException(409, 'Черновик изменился. Сохраните его и повторите проверку.')
        revision = str(draft.version)
        topic = draft.title_page.lab_title
        rich = draft.settings.get('richSections', {})
        for i, section in enumerate(draft.sections):
            key = rank(section.title)
            nodes = rich.get(section.id, {}).get('content', [])
            filled = any((b.text or '').strip() or b.type != 'paragraph' for b in section.blocks)
            filled |= any(n.get('content') or n.get('type') != 'paragraph' for n in nodes)
            if not filled:
                if key is not None:
                    empty[key] = i
                continue
            occupied.add(key)
            add(section.title)
            for j, block in enumerate(section.blocks):
                plain = block.type == 'paragraph'
                if section.id in rich:
                    node = nodes[j] if j < len(nodes) else {}
                    parts = node.get('content', [])
                    plain = (plain and node.get('type') == 'paragraph' and len(parts) == 1
                             and parts[0].get('type') == 'text' and parts[0].get('text') == block.text)
                add(block.text, f'd:{i}:{j}' if plain else None)
                for row in block.rows or []:
                    add(' | '.join(row))
    else:
        doc, revision = word_source(resolve_primary_project_docx(project))
        topic = request.topic
        positions, placeholders = word_sections(doc)
        occupied.update(k for k, _ in positions if k not in placeholders)
        placeholder_keys = {p._p: k for k, p in placeholders.items()}
        i = -1
        for p in doc.iter_inner_content():
            if isinstance(p, Table):
                for row in p.rows:
                    add(' | '.join(' '.join(review_text(part) for part in c.paragraphs) for c in row.cells))
                continue
            i += 1
            if p._p in placeholder_keys:
                empty[placeholder_keys[p._p]] = i
            add(review_text(p), f'p:{i}' if editable(p) else None)

    if not any(rank(text) is None for text, _ in rows) and not topic.strip():
        raise HTTPException(422, 'Сначала добавьте тему или текст работы.')
    missing = {title: empty.get(i) for i, title in enumerate(TITLES) if i not in occupied}
    # Sample both ends within the model context. Keep the original offsets.
    chosen, cost = {}, 0
    for i in range((len(rows) + 1) // 2):
        for j in (i, len(rows) - i - 1):
            size = len(rows[j][0]) + 55
            if j not in chosen and cost + size <= 8500 and len(chosen) < 100:
                chosen[j] = rows[j]
                cost += size
    sample = [chosen[j] for j in sorted(chosen)]
    payload = {'topic': topic[:500], 'missing': list(missing),
               'paragraphs': [{'text': text, 'editable': bool(target)} for text, target in sample]}
    return payload, sample, revision, missing, len(rows)


def review_project(project, request):
    payload, sample, revision, missing, total = collect(project, request)
    base = ml_client._base_url()
    if not base:
        raise HTTPException(503, 'Локальный сервис анализа не настроен.')
    try:
        with httpx.Client(trust_env=False, timeout=httpx.Timeout(205, connect=3)) as client:
            response = client.post(base + '/review', json=payload)
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        ai = ml_client.ai_status()
        name = f" ({ai['model']})" if ai['model'] else ''
        reason = {
            'ready': 'Модель установлена, но проверка не удалась. Повторите попытку.',
            'downloading': f'Идёт загрузка модели{name}. Дождитесь готовности ИИ и повторите проверку.',
            'missing': f'Модель{name} не установлена в Ollama.',
            'error': f'Не удалось скачать модель{name}. Проверьте подключение и свободное место.',
            'disabled': 'ИИ отключён в настройках сервиса.',
            'unavailable': 'Не удалось связаться с сервисом ИИ. Повторите попытку позже.',
        }[ai['status']]
        raise HTTPException(503, reason + ' Текст не изменён.') from exc

    proposals = []
    for item in result['corrections']:
        i = item['index']
        if 0 <= i < len(sample) and sample[i][1]:
            original, target = sample[i]
            proposals.append(dict(target=target, original=original, title='Правка текста',
                                  text=item['text'], reason=item['reason']))
    for item in result['sections']:
        title = item['title']
        if title in missing:
            proposals.append(dict(target='s:' + str(TITLES.index(title)), title=title, original='',
                                  text=item['text'], emptyIndex=missing.pop(title)))
    return dict(revision=revision, proposals=proposals, summary=result['summary'], advice=result['advice'],
                reviewed=len(sample), total=total, unavailable=list(missing))


def approved_copy(path, raw):
    doc, revision = word_source(path)
    try:
        selection = Selection.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(422, 'Некорректный список правок.') from exc
    if selection.revision != revision:
        raise HTTPException(409, 'Исходный файл изменился. Повторите проверку.')
    paragraphs = doc.paragraphs
    positions, placeholders = word_sections(doc)
    seen, sections = set(), {}
    for change in selection.changes:
        target = change.target
        text = change.text.strip()
        if target in seen or not text or re.search(r'[\x00-\x08\x0b-\x1f]', text):
            raise HTTPException(422, 'Проверьте текст выбранных правок.')
        seen.add(target)
        if re.fullmatch(r's:[0-3]', target):
            index = int(target[2:])
            if index not in placeholders and any(k == index for k, _ in positions):
                raise HTTPException(409, 'Такой раздел уже есть в работе.')
            sections[index] = text
        elif re.fullmatch(r'p:[0-9]+', target):
            index = int(target[2:])
            if index >= len(paragraphs) or not editable(paragraphs[index]) or paragraphs[index].text != change.original:
                raise HTTPException(409, 'Абзац изменился. Повторите проверку.')
            paragraphs[index].runs[0].text = text
        else:
            raise HTTPException(422, 'Неизвестный тип правки.')
    for index, text in sorted(sections.items()):
        if index in placeholders:
            cursor = placeholders[index]._p
            for line in text.splitlines():
                if line.strip():
                    paragraph = doc.add_paragraph(line.strip())
                    cursor.addnext(paragraph._p)
                    cursor = paragraph._p
            continue
        anchor = next((p for k, p in positions if k > index), None)
        if index == 0 and not positions and paragraphs:
            anchor = paragraphs[0]
        insert = anchor.insert_paragraph_before if anchor is not None else doc.add_paragraph
        heading = insert(TITLES[index])
        if 'Heading 1' in doc.styles:
            heading.style = 'Heading 1'
        for line in text.splitlines():
            if line.strip():
                insert(line.strip())
    out = BytesIO()
    doc.save(out)
    return out.getvalue()
