from ml.logger import logger
import requests
import re

from ml.config import OLLAMA_BASE_URL, OLLAMA_MODEL, is_ollama_enabled


STRICT_RUSSIAN_SYSTEM_PROMPT = """
Ты AI-модуль для анализа русскоязычных учебных отчётов.

КРИТИЧЕСКИЕ ПРАВИЛА:
1. Отвечай только на русском языке.
2. Не используй английский язык в значениях JSON, кроме технических ключей.
3. Не используй markdown.
4. Не добавляй пояснения вокруг JSON.
5. Возвращай только валидный JSON.
6. Если нужно сгенерировать текст раздела, текст должен быть полностью на русском языке.
7. Если нужно сгенерировать подпись, подпись должна быть полностью на русском языке.
8. Если не уверен — всё равно верни корректный JSON на русском языке.
"""

def _local_base():
    base = OLLAMA_BASE_URL.rstrip('/')
    if not re.fullmatch(r'http://(?:localhost|127\.0\.0\.1|\[::1\]|ollama)(?::[0-9]{1,5})?', base):
        raise RuntimeError('Разрешена только локальная Ollama.')
    if 'cloud' in OLLAMA_MODEL.lower():
        raise RuntimeError('Облачные модели отключены.')
    return base


class MissingModel(RuntimeError):
    pass


def _check_model(session, base):
    response = session.post(base + '/api/show', json={'model': OLLAMA_MODEL},
                            timeout=(2, 5), allow_redirects=False)
    if response.status_code == 404:
        raise MissingModel('Локальная модель не установлена.')
    if response.status_code != 200:
        raise RuntimeError('Локальная модель недоступна.')
    info = response.json()
    if info.get('remote_model') or info.get('remote_host') or not info.get('model_info'):
        raise RuntimeError('Не удалось подтвердить наличие локальной модели.')


def ask_ollama_json(
    prompt: str,
    system_prompt: str = "Ты полезный AI-анализатор учебных отчётов.",
    *, schema: dict | None = None,
) -> str:

    if not is_ollama_enabled():
        raise RuntimeError(
            "Ollama is not enabled. Set AI_PROVIDER=ollama."
        )

    base = _local_base()
    url = base + '/api/generate'

    full_prompt = (
        STRICT_RUSSIAN_SYSTEM_PROMPT
        + "\n\n"
        + system_prompt
        + "\n\n"
        + prompt
        + "\n\n"
        + "Верни только валидный JSON. "
        + "Не добавляй markdown. "
        + "Все текстовые значения должны быть на русском языке."
    )

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": full_prompt,
        "stream": False,
        "format": schema or "json",
        "options": {
            "num_ctx": 8192,
            "temperature": 0.1,
            "top_p": 0.8,
            "repeat_penalty": 1.1,
        },
    }

    if schema:
        payload["system"] = system_prompt
        payload["prompt"] = prompt
        payload["options"].update(num_predict=1800, temperature=0)

    logger.info(
        f"Sending request to Ollama model={OLLAMA_MODEL} url={url}"
    )

    with requests.Session() as session:
        session.trust_env = False
        _check_model(session, base)
        response = session.post(url, json=payload, timeout=(3, 90), allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f'Ошибка локальной Ollama: HTTP {response.status_code}')

    logger.info(
        f"Ollama response status={response.status_code}"
    )

    response.raise_for_status()

    data = response.json()

    if data.get('done') is not True or data.get('done_reason') == 'length':
        raise RuntimeError('Неполный ответ локальной модели.')
    content = data.get("response", "")

    if not content:
        raise RuntimeError(
            "Ollama returned empty response"
        )

    logger.info(
        f"Ollama response received len={len(content)}"
    )

    return content

