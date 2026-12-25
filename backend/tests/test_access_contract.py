"""Offline checks for private route declarations and application-issued sessions."""
from secrets import token_hex

import pytest
from fastapi.routing import APIRoute
from starlette.routing import Mount

from app.api import academic, projects, tasks, users
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import create_access_token
from app.main import app


def requires_account(dependency):
    return dependency.call is get_current_user or any(
        requires_account(child) for child in dependency.dependencies
    )


@pytest.mark.parametrize('module', [projects, users, academic, tasks], ids=['projects','users','academic','tasks'])
def test_private_route_contract(module):
    routes = [r for r in module.router.routes if isinstance(r, APIRoute)]
    assert routes, 'No routes discovered'
    missing = [r.name for r in routes if not requires_account(r.dependant)]
    assert not missing, f'No mandatory account dependency: {missing}'


def test_private_files_not_publicly_mounted():
    from pathlib import Path
    private_dirs = [Path(p).resolve() for p in (settings.projects_dir, settings.input_dir,
                                                settings.output_dir, settings.report_dir)]
    # CI separates directories, whereas Compose nests them inside storage.
    private_dirs.extend(Path(settings.storage_dir).resolve() / child
                        for child in ('projects', 'inputs', 'outputs', 'reports'))
    for route in app.routes:
        if isinstance(route, Mount) and getattr(route.app, 'directory', None):
            public = Path(route.app.directory).resolve()
            for private in private_dirs:
                assert not private.is_relative_to(public) and not public.is_relative_to(private)


@pytest.mark.parametrize('state', ['valid', 'expired', 'account-removed'])
def test_session_lifetime(profile_client, monkeypatch, state):
    auth_client, _ = profile_client
    monkeypatch.setattr(settings, 'auth_secret_key', token_hex(32))
    if state == 'expired':
        monkeypatch.setattr(settings, 'auth_token_expire_minutes', -1)
    uid = 'anna' if state != 'account-removed' else 'absent'
    session = create_access_token(uid, 'anna@example.org')
    r = auth_client.get('/auth/me', headers={'Authorization': 'Bearer ' + session})
    if state == 'valid':
        assert r.status_code == 200 and r.json()['user_id'] == uid
    else:
        assert r.status_code == 401
        assert 'email' not in r.json()


def test_password_storage():
    from app.core.security import hash_password, verify_password
    password = token_hex(12)
    first, second = hash_password(password), hash_password(password)
    assert first != second and first != password
    assert verify_password(password, first) and not verify_password('different', first)
