from base64 import b64decode
from io import BytesIO
from unittest.mock import Mock
from urllib.parse import unquote

import httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.db import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models.user import User
from app.services import doc_service_client
from app.services.document_draft import load_draft, save_draft
from app.services.storage import get_project_root


def auth(uid):
    return {"Authorization": "Bearer " + create_access_token(uid, uid + "@example.org")}


@pytest.fixture
def project(tmp_path, monkeypatch):
    for name in ("storage_dir", "input_dir", "output_dir", "report_dir", "projects_dir"):
        monkeypatch.setattr(settings, name, str(tmp_path / name))
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)
    with session() as db:
        for uid in ("owner", "other"):
            db.add(User(id=uid, email=uid + "@example.org", password_hash="unused"))
        db.commit()

    def override():
        with session() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    with TestClient(app) as client:
        response = client.post("/projects", headers=auth("owner"), json={"user_id": "owner", "title": "Отчёт / работа"})
        assert response.status_code == 201
        yield client, response.json()["project_id"]
    engine.dispose()


def test_docx_preserves_snapshot_and_sends_only_used_images(project, monkeypatch):
    client, pid = project
    draft = load_draft(pid)
    draft.images = [{"image_id": "a", "filename": "graph.png", "path": "/ignored"},
                    {"image_id": "removed", "filename": "removed.jpg"}]
    draft.settings["richSections"] = {"introduction": {
        "type": "doc", "content": [{"type": "figureBlock", "attrs": {"imageId": "a"}}],
    }}
    (get_project_root(pid) / "images" / "graph.png").write_bytes(b"image-bytes")
    save_draft(draft)
    assemble = Mock(wraps=doc_service_client.assemble_from_draft)
    monkeypatch.setattr(doc_service_client, "assemble_from_draft", assemble)
    monkeypatch.setattr(doc_service_client, "download_pdf", Mock(side_effect=AssertionError))
    response = client.post(f"/projects/{pid}/export", headers=auth("owner"),
                           json={"format": "docx", "version": 1, "table_of_contents": True})
    assert response.status_code == 200
    assert "Отчёт _ работа.docx" in unquote(response.headers["content-disposition"])
    assert Document(BytesIO(response.content)).paragraphs
    export_id, payload, path = assemble.call_args.args
    assert export_id == payload["project_id"] != pid
    assert not path.exists()
    assert payload["settings"]["tableOfContents"] is True
    assert payload["settings"]["richSections"] == draft.settings["richSections"]
    image, = payload["images"]
    assert b64decode(image["data_base64"]) == b"image-bytes"
    assert "path" not in image
    assert load_draft(pid) == draft


def test_pdf_uses_same_export_id(project, monkeypatch):
    client, pid = project
    assemble = Mock(wraps=doc_service_client.assemble_from_draft)
    pdf = Mock(wraps=doc_service_client.download_pdf)
    monkeypatch.setattr(doc_service_client, "assemble_from_draft", assemble)
    monkeypatch.setattr(doc_service_client, "download_pdf", pdf)
    response = client.post(f"/projects/{pid}/export", headers=auth("owner"),
                           json={"format": "pdf", "version": 1})
    assert response.status_code == 200 and response.content.startswith(b"%PDF-")
    assert response.headers["content-type"] == "application/pdf"
    assert pdf.call_args.args[0] == assemble.call_args.args[0]


@pytest.mark.parametrize("uid, fmt, version, status", [
    (None, "docx", 1, 401), ("other", "docx", 1, 403), ("owner", "docx", 2, 409),
    ("owner", "html", 1, 422), ("owner", "pdf", 0, 422),
])
def test_export_rejected(project, monkeypatch, uid, fmt, version, status):
    client, pid = project
    monkeypatch.setattr(doc_service_client, "assemble_from_draft", Mock(side_effect=AssertionError))
    response = client.post(f"/projects/{pid}/export", headers=auth(uid) if uid else {},
                           json={"format": fmt, "version": version})
    assert response.status_code == status
    if status == 409:
        assert response.json()["details"]["current_version"] == 1


@pytest.mark.parametrize("name", ["../outside.png", "missing.jpg"])
def test_missing_or_invalid_image(project, name):
    client, pid = project
    draft = load_draft(pid)
    draft.images = [{"image_id": "i", "filename": name}]
    draft.settings["richSections"] = {"theory": {
        "type": "doc", "content": [{"type": "figureBlock", "attrs": {"imageId": "i"}}],
    }}
    save_draft(draft)
    response = client.post(f"/projects/{pid}/export", headers=auth("owner"),
                           json={"version": 1, "format": "pdf"})
    assert response.status_code == 422


@pytest.mark.parametrize("failure, status", [(httpx.ReadTimeout("timeout"), 504),
                                              (httpx.ConnectError("unavailable"), 502)])
def test_pdf_failure(project, monkeypatch, failure, status):
    client, pid = project
    monkeypatch.setattr(doc_service_client, "download_pdf", Mock(side_effect=failure))
    response = client.post(f"/projects/{pid}/export", headers=auth("owner"),
                           json={"version": 1, "format": "pdf"})
    assert response.status_code == status
