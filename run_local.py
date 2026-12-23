"""Run preinstalled development services on loopback. Stop owned processes on Ctrl+C."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parent
HOST = '127.0.0.1'
HTTP = build_opener(ProxyHandler({}))


def available(url):
    try:
        with HTTP.open(url, timeout=3) as response:
            return response.status == 200
    except OSError:
        return False


def main():
    web = f'http://{HOST}:3100'
    api = f'http://{HOST}:8634'
    doc = f'http://{HOST}:8633'
    ml = f'http://{HOST}:8620'
    ollama = f'http://{HOST}:11434'
    env = dict(os.environ, NO_PROXY='127.0.0.1,localhost,::1', PYTHONUTF8='1',
               VITE_API_BASE_URL=api, CORS_ORIGINS=web, BACKEND_PUBLIC_URL=api,
               BACKEND_BASE_URL=api, DOC_SERVICE_BASE_URL=doc, SERVICE_URL=doc,
               ML_SERVICE_BASE_URL=ml, ML_SERVICE_URL=ml, OLLAMA_BASE_URL=ollama,
               OLLAMA_HOST=ollama, OLLAMA_NO_CLOUD='1', AI_PROVIDER='ollama')
    children = []

    def start(folder, command, url):
        if available(url):
            print(f'Уже запущено — {url}')
            return
        process = subprocess.Popen(command, cwd=ROOT / folder, env=env)
        children.append(process)
        for _ in range(90):
            if process.poll() is not None:
                break
            if available(url):
                return
            time.sleep(.5)
        raise SystemExit(f'Не удалось запустить {folder} на {url}. Проверьте журнал выше.')

    try:
        if shutil.which('ollama'):
            start('.', ['ollama', 'serve'], ollama + '/api/tags')
        if not available(ollama + '/api/tags'):
            print('Ollama недоступна. Проверка с ИИ отключена.')
        for name, url in [('ml-service', ml), ('doc-service', doc), ('backend', api)]:
            start(name, [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', HOST,
                         '--port', url.rsplit(':', 1)[1]],
                  url + ('/documents/health' if name == 'doc-service' else '/health'))
        start('frontend', ['node', 'node_modules/vite/bin/vite.js', '--host', HOST,
                           '--strictPort', '--port', '3100'], web)
        print(f'Оформлятор — {web}/', flush=True)
        while children:
            time.sleep(1)
            if any(child.poll() is not None for child in children):
                raise SystemExit('Один из процессов остановился. Проверьте журнал выше.')
    except KeyboardInterrupt:
        pass
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()


if __name__ == '__main__':
    main()
