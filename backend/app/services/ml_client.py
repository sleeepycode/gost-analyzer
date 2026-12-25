"""HTTP-клиент ML. Изображения отправляются как multipart без публичных ссылок."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import re

from app.core.config import settings


def _base_url() -> str | None:
    base = (settings.ml_service_base_url or '').strip().rstrip('/')
    if not re.fullmatch(r'http://(?:127\.0\.0\.1|localhost|\[::1\]|ml-service)(?::[0-9]{1,5})?', base):
        return None
    return base


def is_configured() -> bool:
    return _base_url() is not None


def ping() -> dict:
    base = _base_url()
    if not base:
        return {'ok': False, 'error': 'ml_service_base_url не задан'}
    try:
        with httpx.Client(trust_env=False, timeout=10.0) as client:
            response = client.get(f'{base}/health')
        if response.is_success:
            return {'ok': True, 'status_code': response.status_code}
        return {'ok': False, 'status_code': response.status_code, 'error': response.text[:200]}
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}


def analyze_image_file(
    image_path: Path,
    topic: str,
    document_text: str = '',
    project_id: str | None = None,
) -> dict:
    base = _base_url()
    if not base:
        raise RuntimeError('ML не настроен')
    form = {'project_id': project_id or '', 'document_text': document_text, 'topic': topic}
    with image_path.open('rb') as stream, httpx.Client(trust_env=False, timeout=settings.ml_timeout) as client:
        response = client.post(base + '/analyze-upload', data=form, files={'file': (image_path.name, stream)})
        response.raise_for_status()
        result = response.json()
    images = result.get('images') or []
    if images:
        return images[0]
    errors = result.get('errors') or []
    if errors:
        raise RuntimeError(str(errors[0]))
    raise RuntimeError('ML не вернул данные по изображению')


_AI_LABELS = {
    'ready': 'ИИ готов',
    'disabled': 'ИИ отключён',
    'downloading': 'Модель скачивается',
    'missing': 'Модель не установлена',
    'error': 'Ошибка загрузки модели',
    'unavailable': 'ИИ недоступен',
}


def ai_status():
    base = _base_url()
    state, model = ('unavailable' if base else 'disabled'), ''
    if base:
        try:
            response = httpx.get(base + '/health/ai', timeout=8, trust_env=False)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and isinstance(data.get('status'), str) and data['status'] in _AI_LABELS:
                state = data['status']
                if isinstance(data.get('model'), str):
                    model = data['model'][:120]
        except (httpx.HTTPError, ValueError):
            pass
    return {'status': state, 'model': model, 'label': _AI_LABELS[state]}
