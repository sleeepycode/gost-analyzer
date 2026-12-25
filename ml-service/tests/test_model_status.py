from unittest.mock import MagicMock

import pytest

from ml import model_status as ai


@pytest.fixture
def session(monkeypatch):
    ai._failed.clear()
    monkeypatch.setattr(ai, 'is_ollama_enabled', lambda: True)
    client = MagicMock()
    monkeypatch.setattr(ai.requests, 'Session', lambda: client)
    yield client.__enter__.return_value
    ai._failed.clear()


def show(code=200):
    response = MagicMock(status_code=code)
    response.json.return_value = {'model_info': {'family': 'test'}}
    return response


def test_first_start_and_restart(session, monkeypatch):
    def events():
        assert ai.model_status()['status'] == 'downloading'
        yield b'{"status":"success"}'

    monkeypatch.setattr(ai, 'sleep', lambda _: None)
    pull = MagicMock()
    pull.__enter__.return_value.status_code = 200
    pull.__enter__.return_value.iter_lines.side_effect = events
    session.post.side_effect = [ai.requests.ConnectionError(), show(404), pull, show(), show(), show()]
    ai._setup()
    ai._setup()
    assert ai.model_status()['status'] == 'ready'
    assert sum(c.args[0].endswith('/api/pull') for c in session.post.call_args_list) == 1


@pytest.mark.parametrize('lines', [[], [b'{"error":"failed"}'], [b'invalid']])
def test_failure_and_manual_recovery(session, lines):
    pull = MagicMock()
    pull.__enter__.return_value.status_code = 200
    pull.__enter__.return_value.iter_lines.return_value = lines
    session.post.side_effect = [show(404), pull, show(404), show(), show(404)]
    ai._setup()
    assert ai.model_status()['status'] == 'error'
    assert ai.model_status()['status'] == 'ready'
    assert ai.model_status()['status'] == 'missing'


def test_no_download_on_server_error(session):
    session.post.return_value = show(500)
    assert ai.model_status()['status'] == 'unavailable'
    assert session.post.call_count == 1
