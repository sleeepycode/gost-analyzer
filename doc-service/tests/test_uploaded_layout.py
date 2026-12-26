from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm
from PIL import Image

from app.services.document_assembler import _format_body


def test_uploaded_logical_alignment_round_trip():
    doc = Document()
    cases = [
        ('start', None, Align.JUSTIFY), ('end', None, Align.RIGHT),
        ('start', '1', Align.RIGHT), ('end', '1', Align.JUSTIFY),
        ('start', '0', Align.JUSTIFY), ('end', 'false', Align.RIGHT),
        ('left', None, Align.JUSTIFY), ('right', None, Align.RIGHT),
        ('center', None, Align.CENTER),
    ]
    for alignment, bidi, _ in cases:
        p = doc.add_paragraph('Текст абзаца')
        props = p._p.get_or_add_pPr()
        if bidi is not None:
            props.append(parse_xml(f'<w:bidi {nsdecls("w")} w:val="{bidi}"/>'))
        props.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="{alignment}"/>'))
    _format_body(doc)
    stream = BytesIO()
    doc.save(stream)
    result = Document(stream)
    assert [p.alignment for p in result.paragraphs] == [case[2] for case in cases]


def test_uploaded_table_spans_and_repeated_header():
    doc = Document()
    label = doc.add_paragraph('Таблица 1 — Наблюдения')
    table = doc.add_table(rows=3, cols=3)
    table.autofit = False
    for col in table.columns:
        col.width = Cm(7)
    table.cell(0, 0).text = 'Номер'
    table.cell(0, 1).merge(table.cell(0, 2)).text = 'Значения'
    _format_body(doc)
    _format_body(doc)
    assert label.alignment == Align.LEFT and label.paragraph_format.keep_with_next
    assert sum(c.width.cm for c in table.columns) <= 16.51
    assert abs(table.cell(0, 1).width.cm - 11) < 0.01
    assert table.cell(0, 2).text == 'Значения'
    assert len(table.rows[0]._tr.xpath('./w:trPr/w:tblHeader')) == 1
    assert table.cell(0, 0).paragraphs[0].runs[0].font.size.pt == 12


def test_uploaded_picture_caption_and_formula():
    doc = Document()
    stream = BytesIO()
    Image.new('RGB', (120, 60), 'blue').save(stream, 'PNG')
    pic = doc.add_picture(stream, width=Cm(20))
    label = doc.add_paragraph('Рисунок 1 — График')
    formula = doc.add_paragraph()
    formula._p.append(parse_xml('<m:oMath ' + nsdecls('m') +
                              '><m:r><m:t>x = 2</m:t></m:r></m:oMath>'))
    original = formula._p.xml
    _format_body(doc)
    assert abs(pic.width.cm - 16.5) < 0.01
    assert abs(pic.height.cm - 8.25) < 0.01
    assert doc.paragraphs[0].paragraph_format.keep_with_next
    assert label.alignment == Align.CENTER
    assert formula._p.xml == original


def test_gost_structure_and_formula():
    from app.services.gost_layout import format_structure
    doc = Document()
    intro = doc.add_heading('Введение.', 1)
    doc.add_paragraph('Цель работы')
    section = doc.add_heading('Измерения.', 1)
    equation = doc.add_paragraph()
    equation._p.append(parse_xml('<m:oMathPara ' + nsdecls('m') +
                                 '><m:oMath><m:r><m:t>x = 2</m:t></m:r></m:oMath></m:oMathPara>'))
    conclusion = doc.add_heading('Заключение', 1)
    _format_body(doc)
    format_structure(doc, upload=True)
    assert intro.text == 'Введение' and intro.runs[0].font.all_caps
    assert intro.alignment == Align.CENTER and not intro.paragraph_format.page_break_before
    assert section.text == '1 Измерения' and section.runs[0].bold
    assert section.alignment == Align.LEFT and section.paragraph_format.page_break_before
    assert round(section.paragraph_format.first_line_indent.mm, 1) == 12.5
    assert conclusion.paragraph_format.page_break_before and conclusion.runs[0].font.all_caps
    assert equation.text.strip() == '(1)' and equation._p.xpath('.//m:t')[0].text == 'x = 2'
    assert len(equation.paragraph_format.tab_stops) == 2


def test_manual_break_and_number_preserved():
    from app.services.gost_layout import format_structure
    doc = Document()
    doc.add_paragraph('Текст')
    doc.add_page_break()
    heading = doc.add_heading('3. Результаты', 1)
    format_structure(doc, upload=True)
    assert heading.text == '3 Результаты'
    assert not heading.paragraph_format.page_break_before


def test_upload_preserves_cover_and_respects_opt_out(tmp_path, monkeypatch):
    from app.services import document_assembler as assembler

    monkeypatch.setattr(assembler, 'ensure_project_dir', lambda _: tmp_path)
    for existing in (True, False):
        doc = Document()
        if existing:
            doc.add_paragraph('Университет связи').alignment = Align.RIGHT
            doc.add_table(rows=1, cols=1).cell(0, 0).text = 'Выполнил Иванов'
            doc.add_page_break()
        doc.add_heading('Введение', 1)
        doc.add_paragraph('Текст исходного документа')
        doc.save(tmp_path / 'demo.docx')
        for enabled in (False, True):
            assembler.assemble_full_document('demo', {}, {
                'include_title_page': enabled, 'lab_title': 'Новая тема',
            })
            result = Document(tmp_path / 'demo_final.docx')
            text = ' '.join(p.text for p in result.paragraphs)
            assert text.count('Текст исходного документа') == 1
            assert text.count('Новая тема') == int(enabled and not existing)
            if existing:
                assert result.paragraphs[0].alignment == Align.RIGHT
                assert result.tables[0].cell(0, 0).text == 'Выполнил Иванов'
