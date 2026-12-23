"""Word page layout, native fields and list numbering for editor drafts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

from app.core.config import settings


WORK_TYPES = {
    'laboratory': 'Лабораторная работа',
    'practical': 'Практическая работа',
    'coursework': 'Курсовая работа',
}


class ReportOptions(BaseModel):
    """Only layout fields from the saved editor snapshot, never the live profile."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)

    font_family: Literal['Times New Roman', 'Arial', 'Calibri'] = Field(
        default_factory=lambda: settings.font_name, alias='fontFamily')
    font_size: Literal[10, 12, 14, 16, 18, 20, 24] = Field(
        default_factory=lambda: settings.font_size_pt, alias='fontSizePt')
    spacing: float = Field(default_factory=lambda: settings.line_spacing, alias='lineSpacing', ge=1, le=3)
    indent: float = Field(default_factory=lambda: settings.first_line_indent_cm,
                          alias='firstLineIndentCm', ge=0, le=5)
    work_type: Literal['laboratory', 'practical', 'coursework'] = Field('laboratory', alias='workType')
    university: str = Field(default_factory=lambda: settings.university_name, max_length=500)
    city: str = Field(default_factory=lambda: settings.city, max_length=120)
    course: int | None = Field(None, ge=1, le=8)
    study_program: str = Field('', alias='studyProgram', max_length=255)
    cover: bool = Field(False, alias='titlePage')
    toc: bool = Field(False, alias='tableOfContents')
    margins: dict = Field(default_factory=dict, alias='pageMargins')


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


def configure(doc, options: ReportOptions):
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    for side in ('left', 'right', 'top', 'bottom'):
        value = options.margins.get(side, getattr(settings, f'margin_{side}_cm') * 10)
        if not isinstance(value, (int, float)) or not 10 <= value <= 40:
            raise ValueError('Поля должны быть от 10 до 40 мм.')
        setattr(section, side + '_margin', Mm(value))
    section.footer_distance = Mm(min(10, section.bottom_margin.mm / 2))
    section.different_first_page_header_footer = options.cover
    footer = section.footer.paragraphs[0]
    footer.alignment = Align.CENTER
    footer.paragraph_format.first_line_indent = Pt(0)
    footer.paragraph_format.line_spacing = 1.0
    field(footer, 'PAGE', '1')

    for name in ('Normal', 'Heading 1', 'Heading 2', 'Heading 3', 'Caption', 'Footer'):
        style = doc.styles[name]
        style.font.name = options.font_family
        fonts = style.element.rPr.rFonts
        for key in ('asciiTheme', 'hAnsiTheme', 'eastAsiaTheme', 'cstheme'):
            fonts.attrib.pop(qn('w:' + key), None)
        style.font.size = Pt(12 if name in ('Caption', 'Footer') else options.font_size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.italic = False
        fmt = style.paragraph_format
        fmt.space_after = Pt(0)
        fmt.line_spacing = options.spacing
        fmt.first_line_indent = Pt(0)
        if name.startswith('Heading'):
            style.font.bold = True
            fmt.alignment = Align.CENTER
            fmt.space_before, fmt.space_after = Pt(12), Pt(6)
            fmt.keep_with_next = True
    normal = doc.styles['Normal'].paragraph_format
    normal.first_line_indent = Cm(options.indent)
    normal.alignment = Align.JUSTIFY


def title_page(doc, title, options: ReportOptions):
    def line(text, gap=0, size=14, bold=False, align=Align.CENTER):
        if not text:
            return
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(gap)
        run = p.add_run(text)
        run.bold = bold
        run.font.name = options.font_family
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.font.size = Pt(size)

    line(options.university, size=12, bold=True)
    line(title.faculty.strip(), 10)
    line(title.department.strip(), 5)
    if options.study_program:
        line('Направление подготовки: ' + options.study_program, 5, 12)

    number = title.lab_number.strip().removeprefix('№').strip()
    heading = WORK_TYPES[options.work_type] + (f' № {number}' if number else '')
    line(heading, 90, 16, True)
    line(title.discipline.strip(), 8)
    line(title.lab_title.strip(), 12, 16, True)

    group = title.student_group.strip()
    course = f'{options.course} курс' if options.course else ''
    details = ', '.join(part for part in (group, course) if part)
    line(details, 80, align=Align.RIGHT)
    if title.student_name.strip():
        line('Выполнил(а): ' + title.student_name.strip(), 6 if details else 80, align=Align.RIGHT)
    if title.reviewer_name.strip():
        line('Проверил(а): ' + title.reviewer_name.strip(), 10, align=Align.RIGHT)
    # Keep the imprint at the foot of the cover regardless of the number of fields.
    imprint = doc.sections[0].first_page_footer.paragraphs[0]
    imprint.alignment = Align.CENTER
    imprint.paragraph_format.first_line_indent = Pt(0)
    imprint.paragraph_format.line_spacing = 1.0
    imprint.paragraph_format.space_after = Mm(8)
    imprint.add_run(f'{options.city}, {settings.year}' if options.city else str(settings.year)).font.size = Pt(14)
    # The body may use a large font and triple spacing. Keep the break on the cover.
    br = doc.add_page_break()
    br.paragraph_format.line_spacing = Pt(1)
    br.paragraph_format.first_line_indent = Pt(0)


def contents(doc):
    p = doc.add_paragraph()
    p.alignment = Align.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.add_run('СОДЕРЖАНИЕ').bold = True
    doc.settings.element.append(element('updateFields', val='true'))
    return doc.add_page_break()


def fill_contents(doc, boundary, width):
    # Cache individual entries with live page references for PDF renderers
    # that do not rebuild Word's TOC on opening a document.
    headings = [p for p in doc.paragraphs if p.style and p.style.name.startswith('Heading')]
    for i, heading in enumerate(headings):
        name = f'gost_heading_{i}'
        key = str(100000 + i)
        heading._p.append(element('bookmarkStart', id=key, name=name))
        heading._p.append(element('bookmarkEnd', id=key))
        entry = boundary.insert_paragraph_before()
        fmt = entry.paragraph_format
        fmt.alignment = Align.LEFT
        fmt.first_line_indent = Pt(0)
        fmt.left_indent = Cm(0 if heading.style.name == 'Heading 1' else 1.25)
        fmt.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        entry.add_run(heading.text + '\t')
        field(entry, f'PAGEREF {name} \\h', '0')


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
