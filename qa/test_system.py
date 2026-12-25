import http.client
import json
from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfReader

from conftest import TEXT, TITLE, URL


def test_sys02(owner):
    assert owner.call('GET', '/health').json()['integrations_ok']
    ai = owner.call('GET', '/health/ai').json()
    assert ai['status'] == 'ready' and ai['model']


def test_auth01(owner):
    owner.call('POST', '/auth/register', 400, json=owner.login)
    owner.call('POST', '/auth/login', 401, json={**owner.login, 'password': 'incorrect'})
    auth = owner.call('POST', '/auth/login', json=owner.login).json()
    assert auth['user_id'] == owner.uid
    owner.call('GET', '/projects', 401, headers={'Authorization': None})


def test_profile01(owner, other):
    url = '/users/me/profile'
    owner.call('PATCH', url, json={'first_name': 'Пример', 'report_settings': {'font_size_pt': 16}})
    owner.call('PATCH', url, 422, json={'report_settings': {'font_size_pt': 13}})
    saved = owner.call('GET', url).json()
    assert saved['first_name'] == 'Пример' and saved['report_settings']['font_size_pt'] == 16
    assert other.call('GET', url).json()['first_name'] != 'Пример'


def test_acad01(owner, other):
    base = '/users/me/'
    tid = owner.call('POST', base+'teachers', 201, json={'full_name': 'Преподаватель'}).json()['id']
    data = {'name': 'Физика', 'teacher_ids': [tid]}
    owner.call('POST', base+'subjects', 201, json=data)
    assert owner.call('GET', base+'subjects').json()[0]['teacher_ids'] == [tid]
    assert other.call('GET', base+'teachers').json() == []
    assert other.call('GET', base+'subjects').json() == []


def test_edit01(owner, draft):
    path, saved = draft
    owner.call('PUT', path+'/draft', 409, params=dict(user_id=owner.uid),
               json=dict(version=saved['version']-1, draft=saved['draft']))
    assert owner.read(path) == saved


def test_access01(owner, other, draft):
    path, saved = draft
    other.call('GET', path+'/draft', 403, params={'user_id': other.uid})
    other.call('DELETE', path, 403)
    other.call('POST', path+'/export', 403, json=dict(format='docx', version=saved['version']))
    assert owner.read(path) == saved


def test_cat01(owner, other):
    ids = [owner.create(f'Опыт {i:02}') for i in range(11)]
    params = dict(q='Опыт', limit=10, sort='title', order='asc')
    pages = [owner.call('GET', '/projects', params=dict(params, offset=i)).json() for i in (0, 10)]
    assert [len(p['items']) for p in pages] == [10, 1]
    assert ['/projects/'+r['project_id'] for p in pages for r in p['items']] == ids
    owner.call('PATCH', ids[0], json=dict(title='Переименовано'))
    assert owner.call('GET', '/projects?q=Переименовано').json()['total'] == 1
    assert other.call('GET', '/projects').json()['total'] == 0
    owner.call('DELETE', ids[0])
    assert owner.call('GET', '/projects').json()['total'] == 10


def export(owner, draft, fmt):
    path, saved = draft
    return owner.call('POST', path+'/export', json=dict(format=fmt, version=saved['version'])).content


def test_exp01(owner, draft):
    doc = Document(BytesIO(export(owner, draft, 'docx')))
    assert any(TEXT in p.text for p in doc.paragraphs)
    assert 'Практическая часть' in doc.paragraphs[0].text
    assert any(t.cell(0, 0).text == 'Время' for t in doc.tables)
    assert owner.read(draft[0]) == draft[1]


def test_exp02(owner, draft):
    pdf = PdfReader(BytesIO(export(owner, draft, 'pdf')))
    spans = []
    for page in pdf.pages:
        page.extract_text(visitor_text=lambda t, cm, tm, font, size:
                          spans.append((t, str((font or {}).get('/BaseFont')), size)))
    assert '12 секунд' in ' '.join(''.join(t for t, _, _ in spans).split())
    assert any('обработки' in t and 'TimesNewRoman' in font and size == 14 for t, font, size in spans)


def test_exp03(owner, draft):
    path, saved = draft
    owner.call('POST', path+'/export', 409, json=dict(format='pdf', version=saved['version']-1))
    owner.call('POST', path+'/export', 422, json=dict(format='exe', version=saved['version']))


def test_ai01(owner, draft):
    path, saved = draft
    owner.call('POST', path+'/review', 409, json=dict(version=saved['version']-1))
    result = owner.call('POST', path+'/review', json=dict(topic='Измерения', version=saved['version'])).json()
    assert result['reviewed'] > 0 and result['summary'].strip()
    assert owner.read(path) == saved


def test_upload01(owner):
    owner.call('POST', '/projects/upload', 400, files={'file': ('bad.txt', b'abc')})


def test_upload02():
    conn = http.client.HTTPConnection('127.0.0.1', 13030, timeout=10)
    try:
        conn.request('POST', '/projects/upload', headers={
            'Content-Length': str(101*1024**2), 'Expect': '100-continue'})
        response = conn.getresponse()
        assert response.status == 413 and '100 МБ' in json.load(response)['message']
    finally:
        conn.close()


def test_word01(processed, other):
    user, path = processed
    for fmt in ('docx', 'pdf'):
        url = path + '/download'
        params = dict(user_id=user.uid, format=fmt)
        data = user.call('GET', url, params=params).content
        assert data == user.call('GET', url, params=params).content
        other.call('GET', url, 403, params=dict(user_id=other.uid, format=fmt))
        if fmt == 'docx':
            doc = Document(BytesIO(data))
            assert any(TEXT in p.text for p in doc.paragraphs)
            assert doc.inline_shapes
        else:
            assert len(PdfReader(BytesIO(data)).pages) >= 1


@pytest.mark.parametrize('content', [b'', b'not a Word document'], ids=['empty', 'broken'])
def test_upload03(owner, content):
    r = owner.session.post(URL+'/projects/upload', files={'file': ('bad.docx', content)}, timeout=10)
    if r.status_code == 200:
        path = '/projects/' + r.json()['project_id']
        r = owner.session.post(URL+path+'/process', data=dict(user_id=owner.uid, **TITLE), timeout=30)
        if r.status_code == 200:
            assert r.json()['status'] == 'error' and r.json()['report']['errors']
            return
    assert r.status_code in (400, 422), (r.status_code, r.text[:200])
    assert r.json().get('message')


def test_task01(processed):
    user, path = processed
    rows = user.call('GET', '/tasks', params=dict(user_id=user.uid)).json()['items']
    assert len(rows) == 1
    ref = '/tasks/' + rows[0]['task_id']
    task = user.call('GET', ref).json()
    assert task['project_id'] == path.split('/')[-1]
    assert task['has_output_pdf'] and task['has_output_docx'] and task['has_report']
    for fmt in ['pdf', 'docx']:
        q = dict(user_id=user.uid, format=fmt)
        assert user.call('GET', ref+'/download', params=q).content == user.call(
            'GET', path+'/download', params=q).content


@pytest.mark.parametrize('family, face, size', [('Arial', 'Arial', 12), ('Calibri', 'Calibri', 16)])
def test_exp04(owner, draft, family, face, size):
    path, saved = draft
    saved['draft']['settings'].update(fontFamily=family, fontSizePt=size, titlePage=True)
    latest = owner.call('PUT', path+'/draft', params=dict(user_id=owner.uid),
                        json=dict(version=saved['version'], draft=saved['draft'])).json()
    pdf = PdfReader(BytesIO(export(owner, (path, latest), 'pdf')))
    assert len(pdf.pages) >= 2 and 'Измерения' in pdf.pages[0].extract_text()
    spans = []
    for page in list(pdf.pages)[1:]:
        page.extract_text(visitor_text=lambda t, cm, tm, font, pt:
                          spans.append((t, str((font or {}).get('/BaseFont')), pt)))
    assert any('обработки' in t and face in f and pt == size for t, f, pt in spans)
