import json
import pytest
from ml import ai_report, ollama_client, service


def test_machine_keys_survive_and_explicit_headings_win(monkeypatch):
    reply = json.dumps({'found_sections': ['theory', 'theory'], 'missing_sections': ['theory']})
    monkeypatch.setattr(ai_report, 'ask_ollama_json', lambda prompt: reply)
    result, used = ai_report.analyze_report_structure('Введение\n' + 'x' * 7000 + '\nЗаключение')
    assert used
    assert result['found_sections'] == ['introduction', 'theory', 'conclusion']
    assert result['missing_sections'] == ['practice', 'references']


@pytest.mark.parametrize('reply', ['not JSON', '{}', '{"found_sections": ["unknown"]}'])
def test_invalid_responses_use_rules(monkeypatch, reply):
    monkeypatch.setattr(ai_report, 'ask_ollama_json', lambda prompt: reply)
    result, used = ai_report.analyze_report_structure('Цель работы\nХод работы\nВыводы')
    assert not used
    assert result['found_sections'] == ['introduction', 'practice', 'conclusion']


def test_offline_analysis_never_invents_content(monkeypatch):
    def offline(prompt):
        raise ConnectionError('offline')
    monkeypatch.setattr(ai_report, 'ask_ollama_json', offline)
    result = service.analyze_project('Введение', analysis_only=True)
    assert not result['meta']['ai_used']
    assert result['found_sections'] == ['introduction']
    assert result['generated_sections'] == result['bibliography'] == []


def test_no_report_generation_for_image_only(monkeypatch):
    monkeypatch.setenv('IMAGE_ANALYSIS_MODE', 'fast')
    monkeypatch.setattr(service, 'analyze_report_structure', lambda text: pytest.fail('unexpected LLM call'))
    result = service.analyze_project('', ['image.png'])
    assert len(result['images']) == 1 and not result['generated_sections']


@pytest.mark.parametrize('host,model', [('https://example.org','local'), ('http://127.0.0.1:11434','x:cloud')])
def test_reject_remote_settings(monkeypatch, host, model):
    monkeypatch.setattr(ollama_client, 'OLLAMA_BASE_URL', host)
    monkeypatch.setattr(ollama_client, 'OLLAMA_MODEL', model)
    with pytest.raises(RuntimeError):
        ollama_client._local_base()


def test_refuse_remote_model_before_sending_text(monkeypatch):
    class Session:
        def post(self, url, **kwargs):
            assert url.endswith('/api/show')
            assert 'prompt' not in kwargs['json']
            assert kwargs['allow_redirects'] is False
            return self

        status_code = 200

        def json(self):
            return {'remote_host': 'example.org', 'model_info': {'x': 1}}

    with pytest.raises(RuntimeError):
        ollama_client._check_model(Session(), 'http://127.0.0.1:11434')
