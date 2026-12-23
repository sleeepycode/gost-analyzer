"""Common layout for uploaded and editor-generated reports (ГОСТ 7.32-2017, §6)."""
import re

from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT as Tab
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor
from docx.text.paragraph import Paragraph

STRUCTURAL = {
    'список исполнителей', 'реферат', 'содержание', 'термины и определения',
    'перечень сокращений и обозначений', 'введение', 'заключение',
    'список использованных источников', 'список литературы', 'список источников',
}
CHAPTERS = {'теоретическая часть', 'практическая часть', 'основная часть', 'ход работы'}
PREFIX = re.compile(r'^\d+(?:\.\d+)*\.?\s+')


def structural(title):
    name = PREFIX.sub('', title.strip()).rstrip('.').casefold()
    return name in STRUCTURAL or bool(re.fullmatch(r'приложение(?:\s+[а-яa-z0-9])?', name))


def section_titles(draft):
    number = 0
    for section in draft.sections:
        title = section.title.strip().rstrip('.')
        if structural(title):
            yield PREFIX.sub('', title)
        elif draft.settings.get('sectionNumbering') is True:
            number += 1
            yield f'{number} {PREFIX.sub("", title) or "Без названия"}'
        else:
            yield title


def _formula(p, width, number):
    # Keep native math intact. A display container forces its own line in Word,
    # so place its single expression between a centre tab and a right tab.
    equations = p._p.xpath('./m:oMath | ./m:oMathPara/m:oMath')
    if len(equations) != 1 or p.text.strip() or p._p.xpath('.//w:drawing|.//w:fldChar'):
        return
    math = equations[0]
    parent = math.getparent()
    if parent.tag == qn('m:oMathPara'):
        parent.addnext(math)
        p._p.remove(parent)
    fmt = p.paragraph_format
    fmt.alignment = Align.LEFT
    fmt.first_line_indent = fmt.left_indent = fmt.right_indent = Pt(0)
    fmt.space_before = fmt.space_after = Pt(21)
    fmt.tab_stops.clear_all()
    fmt.tab_stops.add_tab_stop(Emu(width // 2), Tab.CENTER)
    fmt.tab_stops.add_tab_stop(Emu(width), Tab.RIGHT)
    math.addprevious(p.add_run('\t')._r)
    p.add_run(f'\t({number})').font.size = Pt(12)


def format_structure(doc, *, upload=False, indent=1.25, cover=False):
    chapter = subsection = equation = 0
    prior = None
    appendix = False
    for section in doc.sections:
        width = section.page_width - section.left_margin - section.right_margin
        for p in section.iter_inner_content():
            previous, prior = prior, p
            if not isinstance(p, Paragraph):
                continue
            if cover:
                cover = not bool(p._p.xpath('.//w:br[@w:type="page"]'))
                continue
            text = p.text.strip()
            style = p.style.name if p.style else ''
            if p._p.xpath('.//m:oMath'):
                if not appendix and (not text or re.fullmatch(r'\(\d+\)', text)):
                    equation += 1
                    _formula(p, width, equation)
                continue
            if not text or style.startswith(('TOC', 'List', 'Code')) or p._p.xpath('.//w:fldChar|.//w:drawing'):
                continue
            if style == 'Caption' or re.match(r'^(?:Таблица|Рисунок)\s+(?:[А-ЯA-Z]\.)?\d+', text, re.I):
                p.paragraph_format.line_spacing = 1.0
                if text.endswith('.') and p.runs and p.runs[-1].text.endswith('.') and not p._p.xpath('.//w:fldSimple'):
                    last = p.runs[-1]._r.xpath('./w:t')
                    if last and last[-1].text:
                        last[-1].text = last[-1].text.rstrip('.')
                continue
            main = structural(text)
            top = main or style == 'Heading 1' or (upload and style == 'Normal' and text.casefold().rstrip('.') in CHAPTERS)
            if not top and not style.startswith('Heading'):
                continue
            if main and 'приложение' in text.casefold():
                appendix = True
            if main:
                subsection = 0
            elif top:
                chapter += 1
                subsection = 0
            elif style == 'Heading 2':
                subsection += 1
            fmt = p.paragraph_format
            fmt.keep_with_next = True
            fmt.line_spacing = 1.5
            fmt.alignment = Align.CENTER if main else Align.LEFT
            fmt.first_line_indent = Cm(0 if main else indent)
            if top and previous is not None:
                broken = isinstance(previous, Paragraph) and previous._p.xpath(
                    './w:pPr/w:sectPr | .//w:br[@w:type="page"]')
                if not broken:
                    fmt.page_break_before = True
            simple = p.runs and not p._p.xpath('.//w:fldSimple') and all(not r._r.xpath('./*[not(self::w:rPr or self::w:t)]') for r in p.runs)
            if simple and p.text == ''.join(r.text for r in p.runs):
                last = next(r for r in reversed(p.runs) if r.text.strip())
                last.text = last.text.rstrip().rstrip('.')
                if main:
                    p.runs[0].text = PREFIX.sub('', p.runs[0].text)
                elif upload and not appendix and not p._p.xpath('./w:pPr/w:numPr'):
                    if PREFIX.match(text):
                        p.runs[0].text = re.sub(r'^(\d+(?:\.\d+)*)\.\s+', r'\1 ', p.runs[0].text)
                    elif top or (style == 'Heading 2' and chapter):
                        num = str(chapter) if top else f'{chapter}.{subsection}'
                        p.runs[0].text = num + ' ' + p.runs[0].text
            for run in p.runs:
                run.font.all_caps = main
                run.font.bold = True
                run.font.underline = False
                run.font.color.rgb = RGBColor(0, 0, 0)
