"""Convert Tiptap JSON into editable Word objects."""

from base64 import b64decode
from io import BytesIO
from pathlib import Path
import re

from docx import Document
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.shared import Cm, Emu, Mm, Pt
from PIL import Image
from pydantic import BaseModel, Field

from app.services.report_math import equation
from app.schemas.draft import DocumentDraft, DraftBlock
from app.services.word_layout import ReportOptions, configure, contents, fill_contents, element, list_id, title_page
from app.services.gost_layout import format_structure, section_titles, structural


class Mark(BaseModel):
    type: str
    attrs: dict = Field(default_factory=dict)


class Node(Mark):
    content: list['Node'] = Field(default_factory=list)
    marks: list[Mark] = Field(default_factory=list)
    text: str = ''


ALIGN = {'left': Align.LEFT, 'right': Align.RIGHT, 'center': Align.CENTER, 'justify': Align.JUSTIFY}


def inline(paragraph, node):
    if node.type == 'hardBreak':
        paragraph.add_run().add_break()
        return
    if node.type != 'text':
        raise ValueError(f'Неподдерживаемый фрагмент: {node.type}')
    run = paragraph.add_run(node.text)
    for mark in node.marks:
        if mark.type in ('bold', 'italic', 'underline'):
            setattr(run, mark.type, True)
        elif mark.type == 'strike':
            run.font.strike = True
        elif mark.type == 'code':
            run.font.name = 'Courier New'
        elif mark.type == 'textStyle':
            font = mark.attrs.get('fontFamily')
            if font in ('Arial', 'Times New Roman', 'Calibri'):
                run.font.name = font
            size = re.fullmatch(r'(\d{1,3}(?:\.\d+)?)pt', str(mark.attrs.get('fontSize')))
            if size and 6 <= float(size[1]) <= 96:
                run.font.size = Pt(float(size[1]))


def legacy_node(block: DraftBlock):
    if block.type == 'image':
        return Node(type='figureBlock', attrs={'imageId': block.image_id, 'caption': block.caption})
    if block.type == 'page_break':
        return Node(type='pageBreak')
    if block.type == 'table':
        return Node(type='table', attrs={'caption': block.caption}, content=[
            Node(type='tableRow', content=[
                Node(type='tableCell', content=[Node(type='paragraph', content=[Node(type='text', text=text)])])
                for text in row
            ]) for row in block.rows or []
        ])
    return Node(type=block.type, content=[Node(type='text', text=block.text or '')])


def table_plan(rows):
    occupied = set()
    cells = []
    widths = {}
    columns = 0
    for r, row in enumerate(rows):
        col = 0
        for cell in row.content:
            while (r, col) in occupied:
                col += 1
            w, h = cell.attrs.get('colspan', 1), cell.attrs.get('rowspan', 1)
            if (not isinstance(w, int) or not isinstance(h, int) or
                    not 1 <= w <= 63 - col or not 1 <= h <= len(rows) - r):
                raise ValueError('Некорректный диапазон объединённых ячеек.')
            for y in range(r, r + h):
                for x in range(col, col + w):
                    if (y, x) in occupied:
                        raise ValueError('Пересечение ячеек таблицы.')
                    occupied.add((y, x))
            sizes = cell.attrs.get('colwidth')
            if isinstance(sizes, list):
                for offset, px in enumerate(sizes[:w]):
                    if isinstance(px, (int, float)) and 0 < px <= 10000:
                        widths[col + offset] = px
            cells.append((r, col, h, w, cell))
            col += w
            columns = max(columns, col)
    if not columns or len(rows) * columns > 20000:
        raise ValueError('Пустая или слишком большая таблица.')
    return cells, columns, widths


class WordReport:
    def __init__(self, draft):
        self.doc = Document()
        self.images = {item.get('image_id') or item.get('id'): item for item in draft.images}
        self.targets = {}
        self.links = []
        self.figures = 0
        self.tables = 0
        self.number_captions = draft.settings.get('captionNumbering') is True
        options = ReportOptions.model_validate(draft.settings)
        configure(self.doc, options)
        page = self.doc.sections[0]
        self.width = page.page_width - page.left_margin - page.right_margin
        if options.cover:
            title_page(self.doc, draft.title_page, options)
        self.toc = contents(self.doc) if options.toc else None
        self.options = options

    def bookmark(self, p, key, label):
        if key in self.targets:
            return
        identifier = str(len(self.targets) + 1)
        name = 'report_' + identifier
        self.targets[key] = (name, label)
        p._p.append(element('bookmarkStart', id=identifier, name=name))
        p._p.append(element('bookmarkEnd', id=identifier))

    def resolve_links(self):
        for link, key in self.links:
            if not isinstance(key, str) or key not in self.targets:
                raise ValueError('Ссылка указывает на удалённый объект. Замените её в редакторе.')
            name, label = self.targets[key]
            link.set(qn('w:anchor'), name)
            run = element('r')
            props = element('rPr')
            props.append(element('color', val='24559B'))
            run.append(props)
            text = element('t')
            text.text = label
            run.append(text)
            link.append(run)

    def paragraph(self, p, node, compact=False):
        if node.type == 'heading':
            p.style = 'Heading 3' if node.attrs.get('level') == 3 else 'Heading 2'
        align = node.attrs.get('textAlign')
        if align in ALIGN:
            p.alignment = ALIGN[align]
        elif compact:
            p.alignment = Align.LEFT
        if compact or (align and align != 'justify'):
            p.paragraph_format.first_line_indent = Pt(0)
        for child in node.content:
            if child.type == 'equation':
                p._p.append(equation(child.attrs.get('latex')))
            elif child.type == 'crossReference':
                link = element('hyperlink')
                p._p.append(link)
                self.links.append((link, child.attrs.get('target')))
            else:
                inline(p, child)

    def table(self, node):
        cells, ncols, widths = table_plan(node.content)
        self.tables += 1
        caption = str(node.attrs.get('caption') or '').strip()
        if self.number_captions:
            caption = f'Таблица {self.tables}' + (f' — {caption}' if caption else '')
        if caption:
            label = self.doc.add_paragraph(caption, style='Caption')
            label.alignment = Align.LEFT
            label.paragraph_format.keep_with_next = True
        table = self.doc.add_table(rows=len(node.content), cols=ncols, style='Table Grid')
        table.autofit = False
        available = self.width / 9525  # CSS pixels at 96 dpi
        missing = max(48, (available - sum(widths.values())) / max(1, ncols - len(widths)))
        weights = [widths.get(i, missing) for i in range(ncols)]
        total = sum(weights)
        for col, weight in zip(table.columns, weights):
            col.width = Emu(round(self.width * weight / total))
        for row in table.rows:
            for cell, col in zip(row.cells, table.columns):
                cell.width = col.width
        for r, c, h, w, data in cells:
            target = table.cell(r, c)
            if h > 1 or w > 1:
                target = target.merge(table.cell(r + h - 1, c + w - 1))
            for i, child in enumerate(data.content):
                p = target.add_paragraph() if i else target.paragraphs[0]
                self.block(child, p=p, compact=True)
                if data.type == 'tableHeader':
                    for run in p.runs:
                        run.bold = True
        key = node.attrs.get('referenceId')
        if key:
            self.bookmark(table.cell(0, 0).paragraphs[0], f'table:{key}', f'Таблица {self.tables}')
        if all(c.type == 'tableHeader' for c in node.content[0].content):
            table.rows[0]._tr.get_or_add_trPr().append(element('tblHeader'))

    def picture(self, node):
        item = self.images.get(node.attrs.get('imageId'), {})
        encoded = item.get('data_base64')
        if not isinstance(encoded, str) or not encoded or len(encoded) > 16_000_000:
            raise ValueError('Для экспорта рисунка нужны данные images[].data_base64 (PNG или JPEG).')
        try:
            stream = BytesIO(b64decode(encoded, validate=True))
            with Image.open(stream, formats=('JPEG', 'PNG')) as image:
                width, height = image.size
                image.verify()
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
            raise ValueError('Не удалось прочитать изображение.') from exc
        p = self.doc.add_paragraph()
        p.alignment = Align.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_with_next = True
        requested = node.attrs.get('widthMm', 120)
        if type(requested) not in (int, float) or not 10 <= requested <= 190:
            raise ValueError('Ширина изображения должна быть от 10 до 190 мм.')
        size = min(self.width, Mm(180) * width / height, Mm(requested))
        p.add_run().add_picture(stream, width=Emu(int(size)))
        self.figures += 1
        self.bookmark(p, 'figure:' + str(node.attrs.get('imageId')), f'Рисунок {self.figures}')
        caption = str(node.attrs.get('caption') or item.get('caption') or '').strip()
        if self.number_captions:
            caption = f'Рисунок {self.figures} — {caption or "Изображение"}'
        elif not caption:
            caption = f'Рисунок {self.figures}'
        self.doc.add_paragraph(str(caption), style='Caption').alignment = Align.CENTER

    def block(self, node, p=None, compact=False, depth=0):
        if node.type in ('paragraph', 'heading'):
            self.paragraph(p if p is not None else self.doc.add_paragraph(), node, compact)
        elif node.type in ('orderedList', 'bulletList'):
            start = node.attrs.get('start', 1)
            if not isinstance(start, int) or not 0 <= start <= 2**31 - 1:
                raise ValueError('Некорректное начало списка.')
            number = list_id(self.doc, node.type == 'orderedList', start)
            for item in node.content:
                for i, child in enumerate(item.content):
                    if child.type in ('orderedList', 'bulletList'):
                        self.block(child, depth=depth + 1)
                        continue
                    target = p if p is not None else self.doc.add_paragraph()
                    p = None
                    self.paragraph(target, child, True)
                    fmt = target.paragraph_format
                    fmt.left_indent = Cm(1.25 + 0.75 * depth)
                    if not i:
                        fmt.first_line_indent = Cm(-1.0)
                        props = target._p.get_or_add_pPr().get_or_add_numPr()
                        props.get_or_add_ilvl().val = 0
                        props.get_or_add_numId().val = number
        elif node.type == 'table':
            self.table(node)
        elif node.type == 'pageBreak':
            self.doc.add_page_break()
        elif node.type == 'figureBlock':
            self.picture(node)
        elif node.type == 'blockquote':
            for child in node.content:
                self.block(child)
        else:
            raise ValueError(f'Неподдерживаемый блок: {node.type}')


def write_report(draft: DocumentDraft, output: Path):
    report = WordReport(draft)
    rich = draft.settings.get('richSections', {})
    if not isinstance(rich, dict):
        raise ValueError('Некорректный формат richSections.')
    numbered = draft.settings.get('sectionNumbering') is True
    chapter = 0
    for section, title in zip(draft.sections, section_titles(draft)):
        if not structural(title):
            chapter += 1
        if title:
            report.doc.add_heading(title, 1)
        if section.id in rich:
            root = Node.model_validate(rich[section.id])
            if root.type != 'doc':
                raise ValueError('Ожидался документ Tiptap.')
            children = root.content
        else:
            children = (legacy_node(block) for block in section.blocks)
        subsection = 0
        for position, child in enumerate(children):
            if child.type == 'table' and not child.attrs.get('referenceId'):
                child.attrs['referenceId'] = f'{section.id}:{position}'
            if numbered and not structural(title) and child.type == 'heading':
                subsection += 1
                child.content.insert(0, Node(type='text', text=f'{chapter}.{subsection} '))
            report.block(child)
    if draft.bibliography:
        report.doc.add_heading('Список использованных источников', 1)
        for i, text in enumerate(draft.bibliography, 1):
            p = report.doc.add_paragraph(f'{i}. {text}')
            ids = draft.settings.get('sourceIds')
            key = ids[i-1] if isinstance(ids, list) and len(ids) >= i else f'legacy-{i-1}'
            report.bookmark(p, f'source:{key}', f'[{i}]')
    report.resolve_links()
    format_structure(report.doc, indent=report.options.indent, cover=report.options.cover)
    if report.toc is not None:
        fill_contents(report.doc, report.toc, report.width)
    report.doc.save(output)
