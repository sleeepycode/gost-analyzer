"""Background setup runs only at startup. Status requests never start downloads."""
import json
import os
from threading import Event, Thread
from time import sleep

import requests

from ml.config import OLLAMA_MODEL, is_ollama_enabled
from ml.logger import logger
from ml.ollama_client import MissingModel, _check_model, _local_base

_downloading = Event()
_failed = Event()


def _probe():
    if not is_ollama_enabled():
        return 'disabled'
    try:
        with requests.Session() as session:
            session.trust_env = False
            _check_model(session, _local_base())
        return 'ready'
    except MissingModel:
        return 'missing'
    except (requests.RequestException, RuntimeError, ValueError, AttributeError):
        return 'unavailable'


def model_status():
    state = 'downloading' if _downloading.is_set() else _probe()
    if state == 'ready':
        _failed.clear()
    if state == 'missing' and _failed.is_set():
        state = 'error'
    return {'status': state, 'model': OLLAMA_MODEL}


def _pull():
    with requests.Session() as session:
        session.trust_env = False
        with session.post(
            _local_base() + '/api/pull', json={'model': OLLAMA_MODEL, 'stream': True},
            stream=True, timeout=(3, 180), allow_redirects=False,
        ) as response:
            if response.status_code != 200:
                raise RuntimeError('Ollama rejected download')
            for line in response.iter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if not isinstance(event, dict) or event.get('error'):
                    raise RuntimeError('Ollama download failed')
                if event.get('status') == 'success':
                    _check_model(session, _local_base())
                    return
            raise RuntimeError('Incomplete download')


def _setup():
    for _ in range(30):
        state = _probe()
        if state == 'unavailable':
            sleep(2)
            continue
        if state == 'missing':
            _downloading.set()
            try:
                logger.info('Загрузка модели %s', OLLAMA_MODEL)
                _pull()
                _failed.clear()
                logger.info('Модель %s готова', OLLAMA_MODEL)
            except (requests.RequestException, RuntimeError, ValueError, AttributeError) as exc:
                _failed.set()
                logger.error('Не удалось загрузить %s (%s)', OLLAMA_MODEL, type(exc).__name__)
            finally:
                _downloading.clear()
        return
    logger.warning('Ollama недоступна при запуске ML')


def start_model_setup():
    if is_ollama_enabled() and os.getenv('OLLAMA_AUTO_PULL', '').lower() in ('true', '1'):
        Thread(target=_setup, name='ollama-setup', daemon=True).start()
