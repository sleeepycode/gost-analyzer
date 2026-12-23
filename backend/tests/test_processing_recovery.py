from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException

from app.services import doc_service_client
from app.services.download_files import resolve_task_output, task_output_flags
from app.services.orchestrator import run_doc_service_pipeline


def test_docx_survives_pdf_timeout(tmp_path, monkeypatch):
    def offline(*args):
        raise httpx.ReadTimeout('timeout')

    monkeypatch.setattr(doc_service_client, 'download_pdf', offline)
    word = tmp_path / 'result.docx'
    result = run_doc_service_pipeline(tmp_path / 'source.docx', 'sample', {}, 'topic',
                                      tmp_path / 'result.pdf', word)
    assert result['pdf_unavailable'] and word.read_bytes().startswith(b'PK')


def test_missing_pdf_never_returns_word_instead(tmp_path):
    from types import SimpleNamespace
    word = tmp_path / 'sample.docx'
    word.write_bytes(b'PK')
    task = SimpleNamespace(id='sample', output_path=str(word),
                           payload={'output_paths': {'pdf': None, 'docx': str(word)}})
    assert not task_output_flags(task)['has_output_pdf']
    assert resolve_task_output(task, 'docx')[0] == word
    with pytest.raises(HTTPException) as exc:
        resolve_task_output(task, 'pdf')
    assert exc.value.status_code == 404
