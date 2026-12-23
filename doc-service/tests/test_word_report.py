import base64
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from PIL import Image

from app.schemas.draft import DocumentDraft
from app.services import docx_core
from app.services.draft_assembler import assemble_draft_document


def paragraph(text, **attrs):
    return dict(type='paragraph', content=[dict(type='text', text=text)], attrs=attrs)


def sample():
    p = paragraph('Среднее время отклика составило 12 мс.', textAlign='right')
    p['content'][0]['marks'] = [
        dict(type='bold'), dict(type='italic'), dict(type='underline'),
        dict(type='textStyle', attrs=dict(fontFamily='Arial', fontSize='12pt')),
    ]

    def cell(text, **attrs):
        return dict(type='tableCell', content=[paragraph(text)], attrs=attrs)

    nodes = [
        dict(type='heading', content=[dict(type='text', text='Результаты измерений')]),
        p,
        dict(type='orderedList', attrs=dict(start=3), content=[
            dict(type='listItem', content=[paragraph('Повторить измерение.')]),
            dict(type='listItem', content=[paragraph('Сравнить результаты.')]),
        ]),
        dict(type='table', content=[
            dict(type='tableRow', content=[cell('Время отклика', colspan=2, colwidth=[200, 100])]),
            dict(type='tableRow', content=[cell('Первый запрос'), cell('12 мс')]),
            dict(type='tableRow', content=[cell('Второй запрос'), cell('12 мс')]),
        ]),
    ]
    return DocumentDraft(
        project_id='demo', title_page=dict(lab_title='Измерение времени отклика',
            faculty='Факультет информационных технологий', department='Кафедра связи',
            lab_number='2', discipline='Компьютерные сети', student_group='ИС-01',
            student_name='Иванов И. И.', reviewer_name='Петров П. П.'),
        settings=dict(titlePage=True, pageMargins=dict(left=25), richSections={
            's': dict(type='doc', content=nodes),
        }),
        sections=[dict(id='s', title='Эксперимент', blocks=[dict(id='a', type='paragraph', text='duplicate')]),
                  dict(id='b', title='Заключение', blocks=[dict(id='b', type='paragraph', text='Оба значения совпали.')])],
    )


@pytest.fixture(autouse=True)
def storage(monkeypatch, tmp_path):
    monkeypatch.setattr(docx_core, 'PROJECT_ROOT', tmp_path)


def export(draft):
    return Path(assemble_draft_document(draft.project_id, draft)['output_path'])


def test_editable_word():
    doc = Document(export(sample()))
    page = doc.sections[0]
    assert page.different_first_page_header_footer
    assert round(page.page_width.mm) == 210 and round(page.left_margin.mm) == 25
    assert 'PAGE' in page.footer._element.xml
    paragraphs = {p.text: p for p in doc.paragraphs}
    assert 'duplicate' not in paragraphs and 'Оба значения совпали.' in paragraphs
    assert paragraphs['Эксперимент'].style.name == 'Heading 1'
    assert paragraphs['Результаты измерений'].style.name == 'Heading 2'
    p = paragraphs['Среднее время отклика составило 12 мс.']
    run = p.runs[0]
    assert p.alignment == Align.RIGHT and run.bold and run.italic and run.underline
    assert run.font.name == 'Arial' and run.font.size.pt == 12
    assert 'w:numPr' in paragraphs['Повторить измерение.']._p.xml
    table = doc.tables[0]
    assert table.columns[0].width / table.columns[1].width == pytest.approx(2, abs=.01)
    assert 'gridSpan' in table.cell(0, 0)._tc.xml


def test_fields_and_image():
    draft = sample()
    draft.settings.update(titlePage=False, tableOfContents=True)
    nodes = draft.settings['richSections']['s']['content']
    nodes.extend([dict(type='pageBreak'), dict(type='figureBlock', attrs=dict(imageId='i', caption='Схема'))])
    data = BytesIO()
    Image.new('RGB', (32, 16), 'green').save(data, format='PNG')
    draft.images = [dict(image_id='i', data_base64=base64.b64encode(data.getvalue()).decode())]
    doc = Document(export(draft))
    assert not doc.sections[0].different_first_page_header_footer
    assert 'PAGEREF gost_heading_0' in doc._element.xml and 'updateFields' in doc.settings.element.xml
    assert len(doc.inline_shapes) == 1
    assert any(p.style.name == 'Caption' and p.text == 'Схема' for p in doc.paragraphs)
    assert len(doc._element.xpath('//w:br[@w:type="page"]')) == 2


def test_invalid_merge_keeps_previous_result():
    draft = sample()
    path = export(draft)
    before = path.read_bytes()
    draft.settings['richSections']['s']['content'][-1]['content'][0]['content'][0]['attrs']['rowspan'] = 9999
    with pytest.raises(ValueError):
        export(draft)
    assert path.read_bytes() == before


def test_download_word_via_api():
    from fastapi.testclient import TestClient
    from app.main import create_app

    draft = sample()
    with TestClient(create_app()) as client:
        response = client.post('/documents/assemble-from-draft', json={
            'project_id': draft.project_id, 'draft': draft.model_dump(mode='json'),
        })
    assert response.status_code == 200
    assert 'demo_result.docx' in response.headers['content-disposition']
    doc = Document(BytesIO(response.content))
    assert doc.tables[0].cell(1, 1).text == '12 мс'


@pytest.mark.parametrize('kind, heading', [
    ('laboratory', 'Лабораторная работа'),
    ('practical', 'Практическая работа'),
    ('coursework', 'Курсовая работа'),
])
def test_profile_cover_and_typography(kind, heading):
    draft = sample()
    draft.title_page.lab_number = '№ 2'
    draft.settings.update(
        university='Технический университет', city='Казань', course=3,
        studyProgram='Прикладная информатика', workType=kind,
        fontFamily='Calibri', fontSizePt=16, lineSpacing=1.75, firstLineIndentCm=2,
    )
    doc = Document(export(draft))
    lines = [p.text for p in doc.paragraphs]
    assert lines[0] == 'Технический университет'
    assert heading + ' № 2' in lines
    assert 'Направление подготовки: Прикладная информатика' in lines
    assert 'ИС-01, 3 курс' in lines
    assert 'Выполнил(а): Иванов И. И.' in lines
    assert 'Проверил(а): Петров П. П.' in lines
    assert doc.sections[0].first_page_footer.paragraphs[0].text.startswith('Казань, ')
    assert len(doc._element.xpath('//w:br[@w:type="page"]')) == 1
    style = doc.styles['Normal']
    assert style.font.name == 'Calibri' and style.font.size.pt == 16
    assert style.paragraph_format.line_spacing == 1.75
    assert style.paragraph_format.first_line_indent.cm == pytest.approx(2, abs=.01)
    assert doc.styles['Heading 1'].font.name == 'Calibri'
    run = next(p for p in doc.paragraphs if p.text.startswith('Среднее время')).runs[0]
    assert run.font.name == 'Arial' and run.font.size.pt == 12


def test_empty_profile_does_not_invent_academic_data(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, 'university_name', 'Старый вуз')
    monkeypatch.setattr(settings, 'city', 'Старый город')
    draft = sample()
    draft.title_page.lab_number = ''
    draft.settings.update(university=' ', city='', course=None, studyProgram='', firstLineIndentCm=0)
    doc = Document(export(draft))
    lines = [p.text for p in doc.paragraphs]
    assert 'Лабораторная работа' in lines
    assert doc.sections[0].first_page_footer.paragraphs[0].text == str(settings.year)
    assert 'Старый' not in ''.join(lines)
    assert doc.styles['Normal'].paragraph_format.first_line_indent == 0
    legacy = Document(export(sample()))
    assert legacy.paragraphs[0].text == 'Старый вуз'
    assert legacy.sections[0].first_page_footer.paragraphs[0].text == f'Старый город, {settings.year}'
    assert legacy.styles['Normal'].font.name == settings.font_name


def test_profile_without_cover():
    draft = sample()
    draft.settings.update(titlePage=False, university='Вуз', fontFamily='Arial', lineSpacing=2)
    doc = Document(export(draft))
    assert doc.paragraphs[0].text == 'Эксперимент'
    assert doc.styles['Normal'].font.name == 'Arial'
    assert doc.styles['Normal'].paragraph_format.line_spacing == 2


@pytest.mark.parametrize('option', [
    dict(workType='other'), dict(course=9), dict(fontSizePt=99),
    dict(fontFamily='Unknown'), dict(lineSpacing=0), dict(firstLineIndentCm=-1),
])
def test_invalid_profile_settings(option):
    draft = sample()
    draft.settings.update(option)
    with pytest.raises(ValueError):
        export(draft)


def test_section_numbers_with_rich_and_plain_headings():
    draft = DocumentDraft(project_id='demo', settings={
        'sectionNumbering': True,
        'richSections': {'a': dict(type='doc', content=[
            dict(type='heading', content=[dict(type='text', text=title)])
            for title in ('Цель', 'Задачи')
        ])},
    }, sections=[
        dict(id='a', title='Введение'),
        dict(id='b', title='Опыт', blocks=[dict(id='h', type='heading', text='Ход работы')]),
    ])
    doc = Document(export(draft))
    assert [p.text for p in doc.paragraphs if p.style.name.startswith('Heading')] == [
        'Введение', 'Цель', 'Задачи', '1 Опыт', '1.1 Ход работы']
    assert draft.sections[0].title == 'Введение'


def test_caption_sequences_across_sections():
    data = BytesIO()
    Image.new('RGB', (32, 16), 'green').save(data, format='PNG')
    draft = sample()
    draft.settings['captionNumbering'] = True
    nodes = draft.settings['richSections']['s']['content']
    nodes[-1]['attrs'] = dict(caption='Замеры')
    nodes.append(dict(type='figureBlock', attrs=dict(imageId='i', caption='Схема')))
    draft.images = [dict(image_id='i', data_base64=base64.b64encode(data.getvalue()).decode())]
    from app.schemas.draft import DraftSection
    draft.sections.append(DraftSection(id='next', blocks=[
        dict(id='i2', type='image', image_id='i', caption='График'),
        dict(id='t2', type='table', rows=[['1']], caption='Итоги'),
    ]))
    doc = Document(export(draft))
    labels = [p for p in doc.paragraphs if p.style.name == 'Caption']
    assert [p.text for p in labels] == [
        'Таблица 1 — Замеры', 'Рисунок 1 — Схема', 'Рисунок 2 — График', 'Таблица 2 — Итоги']
    assert labels[0]._p.getnext() == doc.tables[0]._tbl
    assert labels[0].paragraph_format.keep_with_next


def test_equation_image_width_and_forward_links():
    draft = sample()
    draft.settings['sourceIds'] = ['second', 'first']
    draft.bibliography = ['Книга Б', 'Книга А']
    data = BytesIO()
    Image.new('RGB', (40, 20), 'blue').save(data, format='PNG')
    draft.images = [dict(image_id='photo', data_base64=base64.b64encode(data.getvalue()).decode())]
    nodes = draft.settings['richSections']['s']['content']
    nodes[-1]['attrs'] = dict(referenceId='grid')
    nodes.append(dict(type='figureBlock', attrs=dict(imageId='photo', widthMm=65)))
    nodes.insert(0, dict(type='paragraph', content=[
        dict(type='equation', attrs=dict(latex=r'\frac{x^2}{2}')),
        *[dict(type='crossReference', attrs=dict(target=key))
          for key in ('source:first', 'table:grid', 'figure:photo')],
    ]))
    doc = Document(export(draft))
    assert round(doc.inline_shapes[0].width.mm) == 65
    assert '<m:f>' in doc._element.xml and '<m:sSup>' in doc._element.xml
    assert doc._element.xpath('//w:hyperlink/w:r/w:t/text()') == ['[2]', 'Таблица 1', 'Рисунок 1']
    anchors = doc._element.xpath('//w:hyperlink/@w:anchor')
    assert len(set(anchors)) == 3
    assert set(anchors) <= set(doc._element.xpath('//w:bookmarkStart/@w:name'))


@pytest.mark.parametrize('node', [
    dict(type='equation', attrs=dict(latex='')),
    dict(type='crossReference', attrs=dict(target='source:missing')),
])
def test_invalid_inline_objects(node):
    draft = sample()
    draft.settings['richSections']['s']['content'][0]['content'] = [node]
    with pytest.raises(ValueError):
        export(draft)
