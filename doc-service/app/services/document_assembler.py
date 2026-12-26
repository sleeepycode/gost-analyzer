"""Format the uploaded Word package in place on a private copy.

The analysis is advisory. Reconstructing the body from extracted text would
discard equations, references, lists, embedded pictures and merged cells.
"""
from base64 import b64decode
from io import BytesIO
import logging
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor, Emu
from docx.shape import InlineShape
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image

from app.core.config import settings
from app.schemas.draft import DraftTitlePage
from app.services.docx_core import ensure_project_dir, save_json
from app.services.title_page_generator import existing_cover_nodes
from app.services.word_layout import ReportOptions, element, field, title_page
from app.services.gost_layout import format_structure

logger = logging.getLogger(__name__)


LABEL_NUMBER = r'\s+(?:[А-ЯA-Z]\.)?\d+(?:\.\d+)*\s*(?:[—–:-]|$)'
TABLE_LABEL = re.compile('^Таблица' + LABEL_NUMBER, re.I)
FIGURE_LABEL = re.compile('^Рисунок' + LABEL_NUMBER, re.I)


def _fit_table(table, width, labelled):
    columns = list(table.columns)
    widths = [col.width or 0 for col in columns]
    if widths and min(widths) > 0 and sum(widths) > width:
        scale = width / sum(widths)
        for col, size in zip(columns, widths):
            col.width = Emu(int(size * scale))
        # Work on actual cells so merged spans and vertical continuations survive.
        for row in table.rows:
            start = row.grid_cols_before
            for cell in row._tr.tc_lst:
                end = start + cell.grid_span
                cell.width = sum(col.width for col in columns[start:end])
                start = end
        preferred = table._tbl.tblPr.find(qn('w:tblW'))
        if preferred is not None and preferred.get(qn('w:type')) == 'dxa':
            preferred.set(qn('w:w'), str(Emu(width).twips))
    if labelled and len(table.rows) > 1:
        first = table.rows[0]
        if len(first._tr.tc_lst) > 1:
            props = first._tr.get_or_add_trPr()
            if props.find(qn('w:tblHeader')) is None:
                props.append(element('tblHeader'))
    if labelled:
        for node in table._tbl.xpath('./w:tr/w:tc/w:p'):
            paragraph = Paragraph(node, table)
            paragraph.paragraph_format.line_spacing = 1.0
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.first_line_indent = Pt(0)
            for run in paragraph.runs:
                if run.text:
                    run.font.name = settings.font_name
                    run.font.size = Pt(12)


def _normalize_logical_alignment(p):
    # python-docx cannot read the logical OOXML values start/end via p.alignment.
    values = p._p.xpath('./w:pPr/w:jc/@w:val')
    if not values or values[0] not in ('start', 'end'):
        return
    bidi = p._p.xpath('./w:pPr/w:bidi')
    rtl = bool(bidi) and bidi[0].get(qn('w:val')) not in ('0', 'false', 'off')
    right = (values[0] == 'end') != rtl
    p.alignment = Align.RIGHT if right else Align.LEFT


def _format_body(doc):
    for section in doc.sections:
        if section.page_width is None or section.page_height is None or section.page_width <= section.page_height:
            section.page_width, section.page_height = Mm(210), Mm(297)
        for side in ('left', 'right', 'top', 'bottom'):
            setattr(section, side + '_margin', Cm(getattr(settings, 'margin_' + side + '_cm')))
        width = section.page_width - section.left_margin - section.right_margin
        height = section.page_height - section.top_margin - section.bottom_margin
        previous = ''
        for block in section.iter_inner_content():
            if isinstance(block, Table):
                _fit_table(block, width, bool(TABLE_LABEL.match(previous)))
                previous = ''
                continue
            previous = block.text.strip()
            for inline in block._p.xpath('.//wp:inline[.//pic:pic]'):
                shape = InlineShape(inline)
                if shape.width and shape.height:
                    scale = min(width / shape.width, (height - Cm(2)) / shape.height)
                    if 0 < scale < 1:
                        shape.width = Emu(int(shape.width * scale))
                        shape.height = Emu(int(shape.height * scale))
                if not previous:
                    block.alignment = Align.CENTER
                    block.paragraph_format.first_line_indent = Pt(0)
                    block.paragraph_format.keep_with_next = True
    for p in doc.paragraphs:
        _normalize_logical_alignment(p)
        if not p.text.strip() or p._p.xpath('.//w:drawing|.//m:oMath|.//w:pPr/w:numPr'):
            continue
        style = p.style.name if p.style else ''
        if style.startswith(('List', 'TOC', 'Code')):
            continue
        heading = style.startswith('Heading') or style in ('Title', 'Subtitle')
        table_label = TABLE_LABEL.match(p.text.strip())
        figure_label = FIGURE_LABEL.match(p.text.strip())
        special = heading or table_label or figure_label or style == 'Caption' or p.alignment in (Align.CENTER, Align.RIGHT)
        fmt = p.paragraph_format
        fmt.line_spacing = 1.0 if table_label or figure_label or style == 'Caption' else settings.line_spacing
        fmt.first_line_indent = Cm(0 if special else settings.first_line_indent_cm)
        if table_label or heading:
            fmt.keep_with_next = True
        if table_label:
            fmt.alignment = Align.LEFT
        elif figure_label or style == 'Heading 1':
            fmt.alignment = Align.CENTER
        if not special:
            fmt.alignment = Align.JUSTIFY
            fmt.space_before = fmt.space_after = Pt(0)
        for run in p.runs:
            if run.text:
                run.font.name = settings.font_name
                run.font.size = Pt(12 if table_label or figure_label else settings.font_size_pt)
                run.font.color.rgb = RGBColor(0, 0, 0)


def _number_pages(doc, has_cover):
    if has_cover:
        doc.sections[0].different_first_page_header_footer = True
    for index, part in enumerate(doc.sections):
        numbering = part._sectPr.find(qn('w:pgNumType'))
        if numbering is not None:
            numbering.attrib.pop(qn('w:start'), None)
            numbering.set(qn('w:fmt'), 'decimal')
        footers = [part.footer]
        if index and part.different_first_page_header_footer:
            footers.append(part.first_page_footer)
        if doc.settings.odd_and_even_pages_header_footer:
            footers.append(part.even_page_footer)
        for area in footers:
            if index and area.is_linked_to_previous and area is footers[0]:
                continue
            if index and part.different_first_page_header_footer and area is footers[1]:
                area.is_linked_to_previous = False
            paragraphs = area.paragraphs
            numbered = [p for p in paragraphs if any(re.match(r'\s*PAGE\b', code, re.I)
                        for code in p._p.xpath('.//w:instrText/text()|.//w:fldSimple/@w:instr'))]
            if not numbered:
                footer = paragraphs[0] if not paragraphs[0].text and not paragraphs[0].runs else area.add_paragraph()
                field(footer, 'PAGE', '1')
                numbered = [footer]
            for footer in numbered:
                footer.alignment = Align.CENTER
                footer.paragraph_format.first_line_indent = Pt(0)


def _prepend_cover(doc, data):
    body = doc.element.body
    original = set(body)
    first = body[0]
    title = DraftTitlePage.model_validate({k: str(v or '') for k, v in data.items()})
    title_page(doc, title, ReportOptions(titlePage=True))
    # Move only the newly added cover paragraphs, even if the body starts with a table.
    for node in list(body):
        if node not in original and node.tag == qn('w:p'):
            first.addprevious(node)


def _append_images(doc, images):
    number = len(doc.inline_shapes)
    for item in images:
        stream = BytesIO(b64decode(item['data_base64'], validate=True))
        with Image.open(stream, formats=('JPEG', 'PNG')) as image:
            width, height = image.size
            image.verify()
        stream.seek(0)
        p = doc.add_paragraph()
        p.alignment = Align.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.first_line_indent = Pt(0)
        p.add_run().add_picture(stream, width=Cm(min(12, 19 * width / height)))
        number += 1
        label = re.sub(r'^Рисунок\s*\d*\s*[-—–:]?\s*', '', item.get('caption') or '', flags=re.I)
        caption = doc.add_paragraph(f'Рисунок {number}' + (' — ' + label if label else ''))
        caption.alignment = Align.CENTER
        caption.paragraph_format.first_line_indent = Pt(0)


def assemble_full_document(project_id, ml_response, title_page_data, output_filename=None):
    folder = ensure_project_dir(project_id)
    source = folder / f'{project_id}.docx'
    final = folder / (output_filename or f'{project_id}_final.docx')
    if not source.is_file():
        return {'status': 'failed', 'error': 'Исходный DOCX не найден.'}
    doc = Document(source)
    cover = existing_cover_nodes(doc)
    for node in cover:
        doc.element.body.remove(node)
    add_cover = not cover and title_page_data.get('include_title_page', True)
    additions = ml_response.get('uploaded_images') or []
    _append_images(doc, additions)
    _format_body(doc)
    format_structure(doc, upload=True, indent=settings.first_line_indent_cm)
    for node in reversed(cover):
        doc.element.body.insert(0, node)
    _number_pages(doc, bool(cover) or add_cover)
    if add_cover:
        _prepend_cover(doc, title_page_data)
    with TemporaryDirectory(dir=folder) as temp:
        staging = Path(temp) / 'report.docx'
        doc.save(staging)
        staging.replace(final)
    save_json(folder / 'merged_structure.json', {
        'paragraphs_count': len(doc.paragraphs), 'tables_count': len(doc.tables),
        'images_count': len(doc.inline_shapes), 'added_images': len(additions),
        'missing_sections': ml_response.get('missing_sections', []),
    })
    return {'status': 'completed', 'output_path': str(final), 'project_id': project_id}


def _office():
    for name in ('soffice.com', 'soffice', 'libreoffice'):
        if path := shutil.which(name):
            return path
    for root in ('C:/Program Files', 'C:/Program Files (x86)'):
        for name in ('soffice.com', 'soffice.exe'):
            path = Path(root) / 'LibreOffice/program' / name
            if path.is_file():
                return str(path)
    return None


def valid_pdf(path: Path) -> bool:
    if not path.is_file():
        return False
    with path.open('rb') as stream:
        if stream.read(5) != b'%PDF-':
            return False
        stream.seek(max(0, path.stat().st_size - 1024))
        return b'%%EOF' in stream.read()


def convert_docx_to_pdf(docx_path: str, pdf_path: str) -> bool:
    source, destination = Path(docx_path).resolve(), Path(pdf_path).resolve()
    # A per-job profile avoids sharing a GUI session or another conversion's lock.
    try:
        with TemporaryDirectory(dir=destination.parent) as output, TemporaryDirectory() as profile:
            if office := _office():
                result = subprocess.run([
                    office, '-env:UserInstallation=' + Path(profile).resolve().as_uri(),
                    '--headless', '--norestore', '--convert-to', 'pdf:writer_pdf_Export',
                    '--outdir', output, str(source),
                ], capture_output=True, timeout=120)
                if result.returncode:
                    logger.error('LibreOffice exited with code %s', result.returncode)
                    return False
            else:
                from docx2pdf import convert
                convert(str(source), str(Path(output) / (source.stem + '.pdf')))
            generated = Path(output) / (source.stem + '.pdf')
            if not valid_pdf(generated):
                return False
            generated.replace(destination)
            return True
    except Exception:
        logger.exception('PDF conversion failed')
        return False
