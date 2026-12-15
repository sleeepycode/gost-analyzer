"""Word page layout, native fields and list numbering for editor drafts."""

from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

from app.core.config import settings


def element(tag, **attrs):
    node = OxmlElement('w:' + tag)
    for name, value in attrs.items():
        node.set(qn('w:' + name), str(value))
    return node


def field(paragraph, code, cached=''):
    paragraph.add_run()._r.append(element('fldChar', fldCharType='begin', dirty='true'))
    instruction = element('instrText')
    instruction.set(qn('xml:space'), 'preserve')
    instruction.text = f' {code} '
    paragraph.add_run()._r.append(instruction)
    paragraph.add_run()._r.append(element('fldChar', fldCharType='separate'))
    paragraph.add_run(cached)
    paragraph.add_run()._r.append(element('fldChar', fldCharType='end'))


def configure(doc, options, cover):
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    margins = options.get('pageMargins') or {}
    if not isinstance(margins, dict):
        raise ValueError('Некорректные поля страницы.')
    for side in ('left', 'right', 'top', 'bottom'):
        value = margins.get(side, getattr(settings, f'margin_{side}_cm') * 10)
        if not isinstance(value, (int, float)) or not 10 <= value <= 40:
            raise ValueError('Поля должны быть от 10 до 40 мм.')
        setattr(section, side + '_margin', Mm(value))
    section.footer_distance = Mm(min(10, section.bottom_margin.mm / 2))
    section.different_first_page_header_footer = cover
    footer = section.footer.paragraphs[0]
    footer.alignment = Align.CENTER
    footer.paragraph_format.first_line_indent = Pt(0)
    footer.paragraph_format.line_spacing = 1.0
    field(footer, 'PAGE', '1')

    for name in ('Normal', 'Heading 1', 'Heading 2', 'Heading 3', 'Caption', 'Footer'):
        style = doc.styles[name]
        style.font.name = settings.font_name
        fonts = style.element.rPr.rFonts
        for key in ('asciiTheme', 'hAnsiTheme', 'eastAsiaTheme', 'cstheme'):
            fonts.attrib.pop(qn('w:' + key), None)
        style.font.size = Pt(12 if name in ('Caption', 'Footer') else settings.font_size_pt)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.italic = False
        fmt = style.paragraph_format
        fmt.space_after = Pt(0)
        fmt.line_spacing = settings.line_spacing
        fmt.first_line_indent = Pt(0)
        if name.startswith('Heading'):
            style.font.bold = True
            fmt.alignment = Align.CENTER
            fmt.space_before, fmt.space_after = Pt(12), Pt(6)
            fmt.keep_with_next = True
    normal = doc.styles['Normal'].paragraph_format
    normal.first_line_indent = Cm(settings.first_line_indent_cm)
    normal.alignment = Align.JUSTIFY


def title_page(doc, title):
    def line(text, gap=0, size=14, bold=False, align=Align.CENTER):
        if not text:
            return
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(gap)
        run = p.add_run(text)
        run.bold = bold
        run.font.size = Pt(size)

    line(settings.university_name, size=12, bold=True)
    line(title.faculty, 12)
    line(title.department, 6)
    number = f' № {title.lab_number}' if title.lab_number else ''
    line('Лабораторная работа' + number, 64, 16, True)
    line(title.discipline, 8)
    line(title.lab_title, 12, 16, True)
    line(title.student_group, 52, align=Align.RIGHT)
    line(title.student_name, 6 if title.student_group else 52, align=Align.RIGHT)
    if title.reviewer_name:
        line('Проверил(а): ' + title.reviewer_name, 12, align=Align.RIGHT)
    line(f'{settings.city}, {settings.year}', 60)
    doc.add_page_break()


def contents(doc, titles):
    p = doc.add_paragraph()
    p.alignment = Align.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.add_run('Содержание').bold = True
    field(doc.add_paragraph(), r'TOC \o "1-3" \h \z \u', '\n'.join(titles))
    doc.settings.element.append(element('updateFields', val='true'))
    doc.add_page_break()


def list_id(doc, ordered, start):
    # Reuse the template's native single-level definition, restarting each list.
    root = doc.part.numbering_part.element
    style = 'ListNumber' if ordered else 'ListBullet'
    for abstract in root.findall(qn('w:abstractNum')):
        if any(s.get(qn('w:val')) == style for s in abstract.iter(qn('w:pStyle'))):
            num = root.add_num(int(abstract.get(qn('w:abstractNumId'))))
            num.add_lvlOverride(ilvl=0).add_startOverride(start)
            return num.numId
    raise ValueError('Не найден стиль списка Word.')
