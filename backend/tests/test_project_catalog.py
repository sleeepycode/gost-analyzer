from pathlib import Path

import pytest

from app.core.config import settings
from app.core.security import create_access_token
from app.models.project import Project, ProjectStatus
from app.models.task import DocumentTask
from app.services.storage import get_project_root


def auth(uid):
    return {"Authorization": "Bearer " + create_access_token(uid, uid + "@example.org")}


@pytest.fixture
def catalog(profile_client, tmp_path, monkeypatch):
    for name in ("storage_dir", "input_dir", "output_dir", "report_dir", "projects_dir"):
        monkeypatch.setattr(settings, name, str(tmp_path / name))
    client, session = profile_client
    client.headers.update(auth("anna"))
    return client, session


def create(client, title="Физика"):
    response = client.post("/projects", json={"user_id": "anna", "title": title})
    assert response.status_code == 201
    return response.json()["project_id"]


def test_catalog_search_sort_and_paging(catalog):
    client, session = catalog
    create(client, "Оптика")
    create(client, "Атом")
    with session() as db:
        db.add(Project(user_id="anna", source_filename="ЛАБА.docx", metadata_path=""))
        db.add(Project(user_id="ivan", source_filename="ЛАБА.docx", metadata_path=""))
        db.commit()
    data = client.get("/projects?sort=title&order=asc&limit=1&offset=1").json()
    assert data["total"] == 3 and data["items"][0]["title"] == "ЛАБА.docx"
    assert client.get("/projects?q=лаб&source_type=docx").json()["total"] == 1
    assert client.get("/projects?q=ОПТ&status=draft").json()["total"] == 1
    assert client.get("/projects?limit=101").status_code == 422
    assert client.get("/projects?sort=payload").status_code == 422


def test_owner_only(catalog):
    client, _ = catalog
    url = "/projects/" + create(client)
    client.headers.pop("Authorization")
    for method in ("get", "delete", "patch"):
        assert client.request(method, url, json={"title": "x"}).status_code == 401
    assert client.get("/projects").status_code == 401
    client.headers.update(auth("ivan"))
    assert client.get("/projects?user_id=anna").json()["total"] == 0
    assert client.get(url).status_code == 403
    assert client.get(url + "/draft?user_id=anna").status_code == 403
    assert client.patch(url, json={"title": "x"}).status_code == 403
    assert client.delete(url + "?user_id=anna").status_code == 403
    assert client.post("/projects", json={"user_id": "anna"}).status_code == 403


def test_rename_and_export_lifecycle(catalog):
    client, session = catalog
    pid = create(client)
    url = "/projects/" + pid
    with session() as db:
        db.get(Project, pid).payload = None
        db.commit()
    before = client.get("/projects").json()["items"][0]
    assert before["title"] == "Физика"
    assert client.patch(url, json={"title": "  "}).status_code == 422
    renamed = client.patch(url, json={"title": " Практикум "}).json()
    assert renamed["title"] == "Практикум" and renamed["updated_at"] > before["updated_at"]
    draft_url = url + "/draft?user_id=anna"
    draft = client.get(draft_url).json()["draft"]
    assert draft["title_page"]["lab_title"] == "Физика"
    assert client.post(url + "/export", json={"version": 1, "format": "docx"}).status_code == 200
    assert client.get("/projects?status=ready").json()["total"] == 1
    draft["title_page"]["lab_title"] = "Новая тема"
    assert client.put(draft_url, json={"version": 1, "draft": draft}).status_code == 200
    item = client.get("/projects?status=draft").json()["items"][0]
    assert item["title"] == "Практикум" and item["updated_at"] > renamed["updated_at"]


def test_deletion_and_processing_guard(catalog):
    client, session = catalog
    pid = create(client)
    folder = get_project_root(pid)
    url = "/projects/" + pid
    output = Path(settings.output_dir) / "sample.docx"
    output.write_bytes(b"sample")
    other = output.with_name("another.docx")
    other.write_bytes(b"keep")
    with session() as db:
        db.get(Project, pid).status = ProjectStatus.PROCESSING
        db.add(DocumentTask(id="sample", user_id="anna", project_id=pid, original_filename="source.docx",
                            input_path=str(other), output_path=str(output), payload={}))
        db.commit()
    assert client.delete(url).status_code == 409
    assert folder.exists() and output.exists()
    with session() as db:
        db.get(Project, pid).status = ProjectStatus.READY
        db.commit()
    assert client.delete(url).status_code == 200
    assert not folder.exists() and not output.exists() and other.exists()
    assert client.get("/projects").json()["total"] == 0
    with session() as db:
        assert db.get(DocumentTask, "sample") is None


def test_task_cannot_change_another_users_project(catalog):
    client, _ = catalog
    pid = create(client)
    data = dict(project_id=pid, user_id="anna", faculty="f", department="d", student_group="g",
                lab_title="t", lab_number="1", student_name="a", reviewer_name="b", discipline="s")
    response = client.post("/tasks", headers=auth("ivan"), data=data, files={"file": ("test.docx", b"x")})
    assert response.status_code == 403
    assert client.get("/projects?status=draft").json()["total"] == 1
