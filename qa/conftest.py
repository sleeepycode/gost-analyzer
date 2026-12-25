"""Synthetic users and reports for the disposable Compose project only."""
import os
import secrets
import subprocess
from io import BytesIO

import pytest
import requests
from docx import Document
from docx.oxml.ns import qn

URL = 'http://127.0.0.1:13030'
TEXT = 'При измерении время обработки сократилось с 20 до 12 секунд.'
TITLE = dict(faculty='Связь', department='ИТ', student_group='Т-01', lab_title='Измерения',
             lab_number='1', student_name='Тест', reviewer_name='Преподаватель', discipline='Физика')


@pytest.fixture(scope='session', autouse=True)
def isolated():
    container = subprocess.check_output([
        'docker', 'ps', '--filter', 'label=gost.qa=isolated', '--filter',
        'publish=13030', '--format', '{{.Names}}'
    ], text=True).strip()
    if container != 'gost-qa-frontend-1':
        pytest.fail('Start the isolated stack with qa/start.ps1')


class Account:
    def __init__(self):
        self.session = requests.Session()
        self.session.trust_env = False
        self.login = dict(email=f'qa-{secrets.token_hex(8)}@example.com', password=secrets.token_urlsafe(24))
        auth = self.call('POST', '/auth/register', json=self.login).json()
        self.uid = auth['user_id']
        self.session.headers['Authorization'] = 'Bearer ' + auth['access_token']

    def call(self, method, path, status=200, **kwargs):
        r = self.session.request(method, URL + path, timeout=300, **kwargs)
        assert r.status_code == status, (method, path, r.status_code, status)
        return r

    def create(self, title):
        r = self.call('POST', '/projects', 201, json=dict(title=title, user_id=self.uid))
        return '/projects/' + r.json()['project_id']

    def read(self, path):
        return self.call('GET', path + '/draft', params=dict(user_id=self.uid)).json()


@pytest.fixture
def owner():
    return Account()


@pytest.fixture
def other():
    return Account()


@pytest.fixture
def draft(owner):
    path = owner.create('Измерения')
    data = owner.read(path)
    doc = data['draft']
    doc['title_page'] = TITLE
    doc['settings'].update(fontFamily='Times New Roman', fontSizePt=14)
    doc['sections'] = [dict(id='s1', title='Практическая часть', blocks=[
        dict(id='b1', type='paragraph', text=TEXT),
        dict(id='b2', type='table', rows=[['Время', 'Единица'], ['12', 'сек']]),
    ])]
    saved = owner.call('PUT', path+'/draft', params=dict(user_id=owner.uid),
                       json=dict(version=data['version'], draft=doc)).json()
    assert saved['version'] == data['version'] + 1
    return path, saved


def word(width=720, height=600):
    doc = Document()
    doc.add_heading('Практическая часть', 1)
    for value in ('start', 'end'):
        p = doc.add_paragraph(TEXT)
        p._p.get_or_add_pPr().get_or_add_jc().set(qn('w:val'), value)
    # Default dimensions produce an incompressible media part above 1 MiB.
    import struct
    import zlib
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag+data))
    png = (bytes.fromhex('89504e470d0a1a0a') +
           chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(b''.join(bytes(1)+os.urandom(width*3) for _ in range(height)))) +
           chunk(b'IEND', b''))
    doc.add_picture(BytesIO(png))
    buf = BytesIO()
    doc.save(buf)
    if width == 720 and height == 600:
        assert buf.tell() > 1024**2
    return buf.getvalue()


@pytest.fixture(scope='session')
def processed():
    user = Account()
    item = user.call('POST', '/projects/upload', files={'file': ('Опыт.docx', word())}).json()
    path = '/projects/' + item['project_id']
    result = user.call('POST', path+'/process', data=dict(user_id=user.uid, **TITLE)).json()
    assert result['status'] == 'ready', result.get('report', {}).get('errors')
    return user, path
