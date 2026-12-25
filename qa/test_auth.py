"""Behaviour of public forms and protected application APIs on the QA stack."""
import secrets

import pytest
import requests

from conftest import URL


@pytest.fixture
def guest():
    with requests.Session() as session:
        session.trust_env = False
        yield session


@pytest.mark.parametrize('path', [
    '/auth/me', '/users/me/profile', '/users/me/teachers', '/users/me/subjects', '/projects',
])
def test_auth02(guest, path):
    r = guest.get(URL+path, timeout=10)
    assert r.status_code == 401 and r.json()['code'] == 'unauthorized'


def test_auth03(guest):
    email = f'QA-{secrets.token_hex(6)}@example.com'
    data = dict(email=email, password=secrets.token_urlsafe(16), display_name='  Тест  ')
    account = guest.post(URL+'/auth/register', json=data, timeout=10)
    assert account.status_code == 200
    result = account.json()
    assert result['email'] == email.lower() and result['display_name'] == 'Тест'
    assert not {'password', 'password_hash'} & result.keys()
    login = guest.post(URL+'/auth/login', json={**data, 'email': email.lower()}, timeout=10)
    assert login.status_code == 200 and login.json()['user_id'] == result['user_id']
    me = guest.get(URL+'/auth/me', headers={'Authorization': 'Bearer '+login.json()['access_token']},
                   timeout=10)
    assert me.status_code == 200
    assert set(me.json()) == {'email', 'display_name', 'user_id'}


@pytest.mark.parametrize('size', [5, 6, 72, 128, 129])
def test_auth04(guest, size):
    data = dict(email=f'qa-{secrets.token_hex(8)}@example.com', password='a'*size)
    r = guest.post(URL+'/auth/register', json=data, timeout=10)
    if 6 <= size <= 128:
        assert r.status_code == 200
        assert guest.post(URL+'/auth/login', json=data, timeout=10).status_code == 200
    else:
        assert r.status_code == 422


def test_auth05(guest):
    marker = secrets.token_hex(2)
    r = guest.post(URL+'/auth/register', json=dict(email='sample@example.com', password=marker), timeout=10)
    assert r.status_code == 422
    if marker in r.text:
        pytest.fail('Validation response contains the submitted password', pytrace=False)


def test_auth06(owner):
    first = owner.call('POST', '/auth/login', 401, json={**owner.login, 'password': 'wrong-password'})
    second = owner.call('POST', '/auth/login', 401, json={**owner.login, 'email': 'unknown@example.com'})
    assert first.json() == second.json()
    assert 'access_token' not in first.json()


def test_auth07(guest):
    credentials = dict(email=f'qa-{secrets.token_hex(6)}@example.com', password='Проверка'*5)
    response = guest.post(URL+'/auth/register', json=credentials, timeout=10)
    assert response.status_code == 200
    assert guest.post(URL+'/auth/login', json=credentials, timeout=10).status_code == 200


@pytest.mark.parametrize('origin,allowed', [
    ('http://localhost:3000', True), ('https://unrelated.example', False),
])
def test_cors01(guest, origin, allowed):
    r = guest.options(URL+'/projects', headers={
        'Origin': origin, 'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'authorization',
    }, timeout=10)
    if allowed:
        assert r.status_code == 200 and r.headers['Access-Control-Allow-Origin'] == origin
    else:
        assert r.status_code == 400 and 'Access-Control-Allow-Origin' not in r.headers


@pytest.mark.parametrize('action', ['read', 'rename', 'save', 'review', 'analysis', 'suggestions', 'upload'])
def test_access02(owner, draft, other, action):
    path, saved = draft
    query = {'user_id': other.uid}
    operations = {
        'read': ('GET', '', {}),
        'rename': ('PATCH', '', {'json': {'title': 'Другая работа'}}),
        'save': ('PUT', '/draft', {'params': query, 'json': {
            'version': saved['version'], 'draft': saved['draft']}}),
        'review': ('POST', '/review', {'json': {'version': saved['version']}}),
        'analysis': ('GET', '/analysis', {'params': query}),
        'suggestions': ('GET', '/suggestions', {'params': query}),
        'upload': ('POST', '/files', {'data': query, 'files': {'file': ('test.png', b'example')}}),
    }
    method, suffix, kwargs = operations[action]
    other.call(method, path+suffix, 403, **kwargs)
    assert owner.read(path) == saved
    assert other.call('GET', '/projects').json()['total'] == 0


@pytest.mark.parametrize('kind', ['teachers', 'subjects'])
def test_access03(owner, other, kind):
    url = '/users/me/' + kind
    field = 'name' if kind == 'subjects' else 'full_name'
    obj = owner.call('POST', url, 201, json={field: 'Пример'}).json()
    item = url+'/'+obj['id']
    other.call('PATCH', item, 404, json={field: 'Изменено'})
    other.call('DELETE', item, 404)
    assert owner.call('GET', url).json() == [obj]


def test_access04(owner, other):
    teacher = owner.call('POST', '/users/me/teachers', 201, json={'full_name': 'Пример'}).json()
    other.call('POST', '/users/me/subjects', 404, json={'name': 'Физика', 'teacher_ids': [teacher['id']]})
    assert other.call('GET', '/users/me/subjects').json() == []


def test_access05(owner, other):
    owner.call('POST', '/projects', 403, json={'user_id': other.uid, 'title': 'Проверка'})
    for user in [owner, other]:
        assert user.call('GET', '/projects').json()['total'] == 0


def test_auth08(owner):
    data = {**owner.login, 'password': 'б' * 40}
    r = owner.session.post(URL+'/auth/login', json=data, timeout=10)
    assert r.status_code in (401, 422)
    assert 'access_token' not in r.json()


def test_auth09(guest):
    r = guest.post(URL+'/auth/register', json={'email': 'not-an-email', 'password': 'sample12'}, timeout=10)
    assert r.status_code == 422 and 'access_token' not in r.json()


def test_auth10(guest):
    bad = guest.get(URL+'/auth/me', headers={'Authorization': 'Bearer invalid-session'}, timeout=10)
    assert bad.status_code == 401 and bad.json()['code'] == 'invalid_token'


@pytest.mark.parametrize('action', ['create', 'upload', 'update-profile', 'teacher'])
def test_access06(guest, action):
    requests_by_action = {
        'create': ('POST', '/projects', {'json': {'title': 'Новая', 'user_id': 'test'}}),
        'upload': ('POST', '/projects/upload', {'files': {'file': ('work.docx', b'example')}}),
        'update-profile': ('PATCH', '/users/me/profile', {'json': {'first_name': 'Пример'}}),
        'teacher': ('POST', '/users/me/teachers', {'json': {'full_name': 'Пример'}}),
    }
    method, path, kwargs = requests_by_action[action]
    r = guest.request(method, URL+path, timeout=10, **kwargs)
    assert r.status_code == 401 and r.json()['code'] == 'unauthorized'
