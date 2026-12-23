import json
from io import BytesIO
from types import SimpleNamespace

import pytest
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from fastapi import HTTPException

from app.services.content_review import approved_copy, word_source
from app.services import content_review


def test_approval_edits_only_copy(tmp_path):
    path = tmp_path / 'original.docx'
    doc = Document()
    doc.add_paragraph().add_run('old').bold = True
    doc.add_paragraph('unchanged')
    doc.save(path)
    original = path.read_bytes()
    _, revision = word_source(path)
    selection = json.dumps(dict(revision=revision, changes=[
        dict(target='p:0', original='old', text='new'),
        dict(target='s:3', text='conclusion'),
    ]))
    result = Document(BytesIO(approved_copy(path, selection)))
    assert result.paragraphs[0].runs[0].bold
    assert [p.text for p in result.paragraphs][:2] == ['new', 'unchanged']
    assert result.paragraphs[-1].text == 'conclusion'
    assert path.read_bytes() == original

    doc.add_paragraph('later')
    doc.save(path)
    with pytest.raises(HTTPException) as exc:
        approved_copy(path, selection)
    assert exc.value.status_code == 409


def test_fill_only_empty_docx_sections(tmp_path, monkeypatch):
    path = tmp_path / 'sections.docx'
    doc = Document()
    doc.add_heading('1. Теория', 1)
    doc.add_paragraph(' ')
    doc.add_heading('Ход работы', 1)
    doc.add_table(rows=1, cols=1).cell(0, 0).text = '42'
    doc.add_heading('Выводы', 1)
    doc.save(path)
    monkeypatch.setattr(content_review, 'resolve_primary_project_docx', lambda project: path)
    _, _, revision, missing, _ = content_review.collect(
        SimpleNamespace(source_type='docx'), content_review.ReviewRequest(topic='Тест'))
    assert missing == {'Введение': None, 'Теоретическая часть': 0, 'Заключение': 3}
    selection = json.dumps(dict(revision=revision, changes=[
        dict(target='s:1', text='A\nB'), dict(target='s:3', text='C')]))
    result = Document(BytesIO(approved_copy(path, selection)))
    assert [p.text for p in result.paragraphs if p.text.strip()] == [
        '1. Теория', 'A', 'B', 'Ход работы', 'Выводы', 'C']
    assert result.tables[0].cell(0, 0).text == '42'


def test_review_formula_and_table_order(tmp_path, monkeypatch):
    path = tmp_path / 'math.docx'
    doc = Document()
    p = doc.add_paragraph('R = ')
    p._p.append(parse_xml('<m:oMath ' + nsdecls('m') + '><m:f>'
                          '<m:num><m:r><m:t>U</m:t></m:r></m:num>'
                          '<m:den><m:r><m:t>I</m:t></m:r></m:den></m:f></m:oMath>'))
    doc.add_table(rows=1, cols=1).cell(0, 0).text = '6 Ом'
    doc.add_paragraph('Итог измерения')
    doc.save(path)
    monkeypatch.setattr(content_review, 'resolve_primary_project_docx', lambda project: path)
    _, sample, *_ = content_review.collect(SimpleNamespace(source_type='docx'), content_review.ReviewRequest())
    assert sample == [('R = (U)/(I)', None), ('6 Ом', None), ('Итог измерения', 'p:1')]


@pytest.mark.parametrize('state, message', [
    ('missing', 'не установлена'), ('downloading', 'Идёт загрузка'),
    ('error', 'Не удалось скачать'), ('unknown', 'Не удалось связаться'),
])
def test_review_failure_explains_ai_state(monkeypatch, state, message):
    import httpx

    monkeypatch.setattr(content_review, 'collect', lambda *_: ({}, [], '', [], 0))
    monkeypatch.setattr(content_review.ml_client, '_base_url', lambda: 'http://ml-service:8001')

    def offline(*args, **kwargs):
        raise httpx.ConnectError('offline')

    def status(url, **kwargs):
        assert url.endswith('/health/ai')
        return httpx.Response(200, request=httpx.Request('GET', url),
                              json={'status': state, 'model': 'test', 'internal': 'private'})

    monkeypatch.setattr(httpx.Client, 'post', offline)
    monkeypatch.setattr(httpx, 'get', status)
    with pytest.raises(HTTPException) as exc:
        content_review.review_project(None, None)
    assert exc.value.status_code == 503
    assert message in exc.value.detail
    assert 'private' not in exc.value.detail
