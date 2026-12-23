"""
HTTP-клиент doc-service (бэкенд №2).
Контракт: https://sleeepycode-designer-lab-1dc4.twc1.net/docs

Backend №1 не вызывает ML — в apply_ml_changes передаётся topic, ML дергает doc-service.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings


def ping() -> dict:
    base = (settings.doc_service_base_url or '').strip().rstrip('/')
    if not base:
        return {'ok': False, 'error': 'doc_service_base_url не задан'}
    try:
        with httpx.Client(trust_env=False, timeout=10.0) as client:
            response = client.get(f'{base}/documents/health')
        return {'ok': response.is_success, 'status_code': response.status_code}
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}


def _base_url() -> str:
    base = (settings.doc_service_base_url or '').strip().rstrip('/')
    if not base:
        raise RuntimeError('Не задан doc_service_base_url в .env')
    return base


def extract_document(docx_path: Path, project_id: str | None = None) -> dict:
    """POST /documents/extract — multipart: file, project_id."""
    url = f'{_base_url()}/documents/extract'
    data: dict[str, str] = {}
    if project_id:
        data['project_id'] = project_id
    with docx_path.open('rb') as f:
        files = {
            'file': (
                docx_path.name,
                f,
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            )
        }
        with httpx.Client(trust_env=False, timeout=float(getattr(settings, 'doc_service_timeout', 900))) as client:
            response = client.post(url, files=files, data=data or None)
    response.raise_for_status()
    return response.json()


def apply_ml_changes(
    project_id: str,
    title_page: dict,
    topic: str,
    ml_response: dict | None = None,
    uploaded_images: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    POST /documents/apply_ml_changes

    Бэкенд №2: extract уже выполнен для project_id → ML (по topic) → сборка DOCX.
    ml_response не передаём с backend №1, если doc-service сам вызывает ML.
    """
    url = f'{_base_url()}/documents/apply_ml_changes'
    body: dict[str, Any] = {
        'project_id': project_id,
        'title_page': title_page,
        'topic': topic,
        'return_analysis': True,
    }
    if ml_response is not None:
        body['ml_response'] = ml_response
    if uploaded_images:
        body['uploaded_images'] = uploaded_images

    with httpx.Client(trust_env=False, timeout=float(getattr(settings, 'doc_service_timeout', 900))) as client:
        response = client.post(url, json=body)

    if response.status_code >= 400:
        detail = response.text[:500]
        raise RuntimeError(f'doc-service apply_ml_changes: {response.status_code} {detail}')

    content_type = (response.headers.get('content-type') or '').lower()
    if 'application/json' in content_type and response.content:
        return response.json()
    return {'status': 'completed', 'project_id': project_id}


def assemble_from_draft(
    project_id: str,
    draft: dict[str, Any],
    dest_path: str | Path,
) -> Path:
    """POST /documents/assemble-from-draft — собрать DOCX из редакторского черновика."""
    url = f'{_base_url()}/documents/assemble-from-draft'
    body = {'project_id': project_id, 'draft': draft}
    with httpx.Client(trust_env=False, timeout=float(getattr(settings, 'doc_service_timeout', 900))) as client:
        response = client.post(url, json=body)
    response.raise_for_status()

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(response.content)
    return dest


def get_project_info(project_id: str) -> dict[str, Any]:
    """GET /documents/info/{project_id}"""
    url = f'{_base_url()}/documents/info/{project_id}'
    with httpx.Client(trust_env=False, timeout=30.0) as client:
        response = client.get(url)
    response.raise_for_status()
    return response.json()


def download_docx(project_id: str, dest_path: str | Path) -> Path:
    """GET /documents/download/{project_id} — готовый DOCX."""
    url = f'{_base_url()}/documents/download/{project_id}'
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(trust_env=False, timeout=float(getattr(settings, 'doc_service_timeout', 900))) as client:
        response = client.get(url)
    response.raise_for_status()
    dest.write_bytes(response.content)
    return dest


def download_pdf(project_id: str, dest_path: str | Path) -> Path:
    """GET /documents/download-pdf/{project_id} — готовый PDF для пользователя."""
    url = f'{_base_url()}/documents/download-pdf/{project_id}'
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(trust_env=False, timeout=float(getattr(settings, 'doc_service_timeout', 900))) as client:
        response = client.get(url)
    response.raise_for_status()
    if not response.content.startswith(b'%PDF-') or b'%%EOF' not in response.content[-1024:]:
        raise httpx.DecodingError('Получен неполный PDF.')
    dest.write_bytes(response.content)
    return dest
