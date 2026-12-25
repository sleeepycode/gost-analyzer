"""Stop only containers in the disposable QA project. Run sequentially."""
import subprocess
import time
from contextlib import contextmanager

from conftest import URL


@contextmanager
def outage(service):
    assert service in ('ml-service', 'doc-service')
    name = 'gost-qa-' + service + '-1'
    project = subprocess.check_output(
        ['docker', 'inspect', '-f', '{{index .Config.Labels "com.docker.compose.project"}}', name],
        text=True).strip()
    assert project == 'gost-qa'
    try:
        subprocess.run(['docker', 'stop', name], check=True, timeout=40)
        yield
    finally:
        subprocess.run(['docker', 'start', name], check=True, timeout=40)


def wait_ready(owner):
    for _ in range(60):
        health = owner.session.get(URL + '/health', timeout=10)
        if health.ok and health.json()['integrations_ok']:
            return
        time.sleep(1)
    raise AssertionError('Services did not recover')


def test_recovery01(owner, draft):
    path, saved = draft
    with outage('ml-service'):
        assert owner.call('GET', '/health/ai').json()['status'] == 'unavailable'
        owner.call('POST', path+'/review', 503, json=dict(version=saved['version']))
        assert owner.read(path) == saved
        doc = owner.call('POST', path+'/export', json=dict(format='docx', version=saved['version']))
        assert doc.content.startswith(b'PK')
    wait_ready(owner)
    assert owner.call('GET', '/health/ai').json()['status'] == 'ready'


def test_recovery02(owner, draft):
    path, saved = draft
    options = dict(format='pdf', version=saved['version'])
    with outage('doc-service'):
        owner.call('POST', path+'/export', 502, json=options)
        assert owner.read(path) == saved
    wait_ready(owner)
    assert owner.call('POST', path+'/export', json=options).content.startswith(b'%PDF-')
