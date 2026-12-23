from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.api.academic import router as academic_router
from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.tasks import router as tasks_router
from app.api.projects import router as projects_router
from app.core.config import settings, ensure_dirs, get_cors_origins
from app.core.db import init_db
from app.services.ml_client import ai_status
from app.services.orchestrator import check_integrations


def create_app() -> FastAPI:
    ensure_dirs()
    init_db()

    app = FastAPI(title=settings.app_name, debug=settings.debug)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
        expose_headers=['Content-Disposition'],
    )
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(academic_router)
    app.include_router(tasks_router)
    app.include_router(projects_router)

    # Раздача файлов проекта по HTTP, чтобы ML и Doc Service могли брать картинки по URL.
    app.mount(
        '/storage',
        StaticFiles(directory=Path(settings.storage_dir)),
        name='storage',
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get('code', f'http_{exc.status_code}'))
            message = str(exc.detail.get('message', 'HTTP error'))
            details = exc.detail.get('details')
        else:
            code = f'http_{exc.status_code}'
            message = str(exc.detail)
            details = None
        return JSONResponse(
            status_code=exc.status_code,
            content={'code': code, 'message': message, 'details': details},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                'code': 'validation_error',
                'message': 'Некорректные входные данные.',
                'details': jsonable_encoder(exc.errors()),
            },
        )

    app.get('/health/ai')(ai_status)

    @app.get('/health')
    def healthcheck():
        integrations = check_integrations()
        doc_ok = integrations['doc_service'].get('ok')
        ml_ok = integrations.get('ml', {}).get('ok', True) if 'ml' in integrations else True
        return {
            'status': 'ok',
            'integrations': integrations,
            'integrations_ok': doc_ok and ml_ok,
            'note': 'DOCX/ГОСТ — doc-service; изображения — ML (если ml_service_base_url задан).',
        }

    return app


app = create_app()
