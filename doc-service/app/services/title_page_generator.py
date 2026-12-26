from __future__ import annotations

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Pt

from app.core.config import settings
from docx.oxml.ns import qn


TITLE_KEYWORDS = [
    "министерство", "университет", "институт", "кафедра", "факультет",
    "лабораторная работа", "выполнил", "проверил", "руководитель", "москва"
]

BODY_START_KEYWORDS = [
    "введение", "цель работы", "цель лабораторной работы", "ход работы",
    "теоретические сведения", "практическая часть", "выполнение работы", "заключение"
]


def normalize_text(text: str) -> str:
    return " ".join(text.lower().strip().split())


def is_title_like(text: str) -> bool:
    t = normalize_text(text)
    return any(keyword in t for keyword in TITLE_KEYWORDS)


def is_body_start(text: str) -> bool:
    t = normalize_text(text)
    return any(t.startswith(keyword) for keyword in BODY_START_KEYWORDS)


def _find_body_start_index(blocks: list) -> int | None:
    for i, block in enumerate(blocks[:40]):
        if hasattr(block, 'text') and block.text.strip():
            if is_body_start(block.text.strip()):
                return i
    return None


def existing_cover_nodes(doc: Document) -> list:
    """Возвращает элементы титула до разрыва страницы или начала основной части."""
    blocks = list(doc.element.body)[:40]
    lines = []
    for i, node in enumerate(blocks):
        if node.tag == qn("w:sectPr"):
            return []
        text = ' '.join(node.xpath('.//w:t/text()'))
        if is_body_start(text) or (i and node.xpath('./w:pPr/w:pageBreakBefore')):
            break
        lines.append(text)
        if node.xpath('.//w:br[@w:type="page"]|./w:pPr/w:sectPr'):
            i += 1
            break
    else:
        return []
    prefix = normalize_text(' '.join(lines))
    authors = ('выполнил', 'проверил', 'руководитель', 'студент', 'преподаватель')
    school = ('университет', 'институт', 'кафедра', 'факультет', 'министерство')
    work = ('лабораторная работа', 'практическая работа', 'курсовая работа', 'отчёт', 'отчет')
    matches = sum(any(marker in prefix for marker in group) for group in (authors, school, work))
    return blocks[:i] if matches >= 2 else []


def remove_existing_title_page(doc: Document) -> None:
    """Удаляет существующий титульный лист из документа"""
    from app.services.docx_parser import iter_block_items
    blocks = list(iter_block_items(doc))
    body_start_index = _find_body_start_index(blocks)
    
    # Stop at an explicit cover page break, preserving any following abstract.
    for index, block in enumerate(blocks[:body_start_index or 40]):
        if hasattr(block, '_p') and block._p.xpath('.//w:br[@w:type="page"]'):
            body_start_index = index + 1
            break
    if not body_start_index:
        return
    prefix = blocks[:body_start_index]
    # A later heading alone is not evidence that preceding content is a cover.
    if any(not hasattr(b, 'text') or b._p.xpath('.//w:drawing|.//m:oMath') for b in prefix):
        return
    text = normalize_text(' '.join(b.text for b in prefix))
    if not (any(word in text for word in ('выполнил', 'проверил', 'руководитель'))
            and any(word in text for word in ('университет', 'кафедра', 'лабораторн', 'отчёт', 'отчет'))):
        return
    for block in prefix:
        block._p.getparent().remove(block._p)


def generate_title_page(
    input_path: str,
    output_path: str,
    department: str,
    discipline: str,
    lab_number: str,
    lab_title: str,
    student_group: str,
    student_name: str,
    reviewer_name: str,
) -> None:
    """
    Генерирует титульный лист по каноничному формату
    """
    doc = Document(input_path)

    remove_existing_title_page(doc)

    first_paragraph = doc.paragraphs[0] if doc.paragraphs else doc.add_paragraph()

    def insert_title_paragraph(text: str, alignment: WD_ALIGN_PARAGRAPH, size: int | float = None,
                                  bold: bool = False, space_before: float = 0, space_after: float = 0):
        paragraph = first_paragraph.insert_paragraph_before(text)
        paragraph.alignment = alignment
        paragraph.paragraph_format.space_before = Pt(space_before)
        paragraph.paragraph_format.space_after = Pt(space_after)
        paragraph.paragraph_format.line_spacing = 1.5
        for run in paragraph.runs:
            run.font.name = settings.font_name
            run.font.size = Pt(size or settings.font_size_pt)
            run.bold = bold
        return paragraph

    title_lines = [
        (f"{settings.year}", WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        (f"{settings.city},", WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, None, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, None, False, 0, 0),
        (f"{reviewer_name}", WD_ALIGN_PARAGRAPH.RIGHT, settings.font_size_pt, False, 0, 0),
        (f"Проверил:", WD_ALIGN_PARAGRAPH.RIGHT, settings.font_size_pt, False, 0, 0),
        (f"{student_name}", WD_ALIGN_PARAGRAPH.RIGHT, settings.font_size_pt, False, 0, 0),
        (f"Выполнил: студент группы {student_group}", WD_ALIGN_PARAGRAPH.RIGHT, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        (f'«{lab_title}»', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('на тему:', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        (f"по дисциплине «{discipline}»", WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        (f"Отчет по лабораторной работе №{lab_number}", WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        (f"Кафедра «{department}»", WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, False, 0, 0),
        ('«Московский технический университет связи и информатики»', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('образовательное учреждение высшего образования', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('бюджетное', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('Ордена трудового Красного Знамени федеральное государственное', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('МАССОВЫХ КОММУНИКАЦИЙ РОССИЙСКОЙ ФЕДЕРАЦИИ', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0),
        ('МИНИСТЕРСТВО ЦИФРОВОГО РАЗВИТИЯ, СВЯЗИ И', WD_ALIGN_PARAGRAPH.CENTER, settings.font_size_pt, True, 0, 0)
    ]

    for text, alignment, size, bold, space_before, space_after in reversed(title_lines):
        insert_title_paragraph(text, alignment, size, bold, space_before, space_after)

    page_break_paragraph = first_paragraph.insert_paragraph_before('')
    page_break_run = page_break_paragraph.add_run()
    page_break_run.add_break(WD_BREAK.PAGE)

    doc.save(output_path)