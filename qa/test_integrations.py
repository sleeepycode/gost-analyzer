"""Tests crossing nginx, PostgreSQL, storage, rendering and review boundaries."""
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from io import BytesIO
from threading import Barrier
from zipfile import ZipFile

import pytest

from docx import Document

from conftest import TEXT, TITLE, URL, word


@pytest.fixture(params=[(64, 64), (720, 600)], ids=['small', 'large'])
def image(request):
    with ZipFile(BytesIO(word(*request.param))) as doc:
        return doc.read(next(n for n in doc.namelist() if n.startswith('word/media/')))


def test_int01(owner, image):
    path = '/users/me/avatar'
    owner.call('POST', path, 422, files={'file': ('bad.png', b'not an image')})
    response = owner.call('POST', path, files={'file': ('photo.png', image)})
    avatar = response.json()['avatar_url']
    assert avatar.startswith('/storage/avatars/')
    assert owner.call('GET', avatar).content.startswith(bytes.fromhex('ffd8'))
    owner.call('PATCH', '/users/me/profile', json={'avatar_url': None})
    owner.call('GET', avatar, 404)


def test_int02(owner, draft, image):
    path, saved = draft
    graphic = image
    uploaded = owner.call('POST', path+'/files', data={'user_id': owner.uid},
                          files={'file': ('plot.png', graphic)})
    assert uploaded.json()['file_type'] == 'image'
    doc = saved['draft']
    doc['images'] = [{'filename': 'plot.png', 'image_id': 'plot'}]
    doc['sections'][0]['blocks'].append(
        dict(id='b3', type='image', image_id='plot', caption='График'))
    latest = owner.call('PUT', path+'/draft', params=dict(user_id=owner.uid),
                        json=dict(version=saved['version'], draft=doc)).json()
    response = owner.call('POST', path+'/export', json=dict(format='docx', version=latest['version']))
    rendered = Document(BytesIO(response.content))
    assert rendered.inline_shapes and rendered.tables
    assert any(TEXT in p.text for p in rendered.paragraphs)


def test_int03(owner):
    upload = owner.call('POST', '/projects/upload', files={'file': ('Текст.docx', word())}).json()
    path = '/projects/'+upload['project_id']
    query = dict(user_id=owner.uid)
    owner.call('GET', path+'/analysis', 404, params=query)
    current = owner.call('POST', path+'/analyze', params=query).json()['analysis']
    assert TEXT in current['preview']['paragraphs']
    assert owner.call('GET', path+'/analysis', params=query).json()['analysis'] == current


def test_int04(owner, draft):
    path, saved = draft
    gate = Barrier(2)
    def write(label):
        doc = deepcopy(saved['draft'])
        doc['title_page']['lab_title'] = label
        gate.wait(timeout=10)
        response = owner.session.put(URL+path+'/draft', params={'user_id': owner.uid},
                                     json=dict(draft=doc, version=saved['version']), timeout=20)
        return response.status_code, label
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(write, ('Вариант А', 'Вариант Б')))
    assert [code for code, _ in results] == [200, 409]
    latest = owner.read(path)
    assert latest['version'] == saved['version']+1
    assert latest['draft']['title_page']['lab_title'] == results[0][1]


def test_int05(processed):
    owner, path = processed
    rows = owner.call('GET', '/tasks', params=dict(user_id=owner.uid)).json()['items']
    ref = '/tasks/'+rows[0]['task_id']
    report = owner.call('GET', ref+'/report', params=dict(user_id=owner.uid))
    assert report.headers['content-type'].startswith('application/json')
    assert isinstance(report.json(), dict) and report.json()
    assert owner.call('GET', ref).json()['project_id'] == path.split('/')[-1]


def test_int06(owner):
    upload = owner.call('POST', '/projects/upload', files={'file': ('Версия.docx', word())}).json()
    path = '/projects/'+upload['project_id']
    old = json.dumps({'revision': 'old', 'changes': []})
    owner.call('POST', path+'/process', 409, data=dict(user_id=owner.uid, review_selection=old, **TITLE))
    assert owner.call('GET', '/tasks', params=dict(user_id=owner.uid)).json()['items'] == []
    assert owner.call('GET', path).json()['status'] == 'uploaded'


def test_int07(owner, draft):
    path, saved = draft
    original = saved['draft']['title_page']['lab_title']
    result = owner.call('POST', path+'/export', json=dict(format='pdf', version=saved['version']))
    assert result.headers['Content-Type'].startswith('application/pdf')
    assert 'no-store' in result.headers['Cache-Control']
    from urllib.parse import unquote
    assert original+'.pdf' in unquote(result.headers['Content-Disposition'])


def test_int08(owner, other):
    path = owner.create('Закрытые изображения')
    content = word(64, 64)
    with ZipFile(BytesIO(content)) as package:
        picture = package.read(next(n for n in package.namelist() if n.startswith('word/media/')))
    owner.call('POST', path+'/files', data={'user_id': owner.uid}, files={'file': ('рисунок.png', picture)})
    url = path + '/images/рисунок.png'
    result = owner.call('GET', url)
    assert result.content == picture and 'no-store' in result.headers['Cache-Control']
    other.call('GET', url, 403)
    owner.call('GET', url, 401, headers={'Authorization': None})
    owner.call('GET', '/storage'+url, 404)
    owner.call('GET', '/storage'+path+'/document.json', 404)


def test_int09(processed, other):
    user, _ = processed
    rows = user.call('GET', '/tasks').json()['items']
    assert len(rows) == 1
    task = '/tasks/' + rows[0]['task_id']
    assert other.call('GET', '/tasks').json()['items'] == []
    other.call('GET', task, 404)
    other.call('GET', task+'/download', 404, params={'user_id': other.uid})
    other.call('GET', task+'/report', 404, params={'user_id': other.uid})
    other.call('DELETE', task, 404, params={'user_id': other.uid})
    assert user.call('GET', task).json()['has_output_docx']
