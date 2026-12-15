import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models.user import User
from app.models.user_profile import UserProfile


URL = "/users/me/profile"


def auth(uid):
    return {"Authorization": "Bearer " + create_access_token(uid, uid + "@example.org")}


@pytest.fixture
def profile_client(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)
    with session() as db:
        for uid in ("anna", "ivan"):
            db.add(User(id=uid, email=uid + "@example.org", password_hash="unused", display_name=uid))
        db.commit()

    def override():
        with session() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    with TestClient(app) as client:
        yield client, session
    engine.dispose()


def test_existing_user_gets_defaults_without_writes(profile_client):
    client, session = profile_client
    response = client.get(URL, headers=auth("anna"))
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "anna@example.org" and data["display_name"] == "anna"
    assert "password_hash" not in data
    assert data["report_settings"]["font_size_pt"] == 14
    assert data["report_settings"]["page_margins"] == {"top": 20, "right": 15, "bottom": 20, "left": 30}
    with session() as db:
        assert db.get(UserProfile, "anna") is None


def test_partial_updates_and_account_isolation(profile_client):
    client, session = profile_client
    headers = auth("anna")
    response = client.patch(URL, headers=headers, json={
        "first_name": " Анна ", "last_name": "Иванова", "display_name": " Аня ",
        "middle_name": "Сергеевна", "course": 3, "student_group": "ИС-01",
        "faculty": "ФИТ", "department": "Кафедра ИС", "university": "МТУСИ",
        "study_program": "Информатика", "city": "Москва", "avatar_url": "https://example.org/a.png",
        "report_settings": {"font_family": "Arial", "page_margins": {"right": 22}, "title_page": False},
    })
    assert response.status_code == 200
    assert response.json()["first_name"] == "Анна"
    assert client.get("/auth/me", headers=headers).json()["display_name"] == "Аня"
    second = client.patch(URL, headers=headers, json={
        "middle_name": None, "city": "   ", "report_settings": {"page_margins": {"left": 25}},
    })
    assert second.status_code == 200
    data = client.get(URL, headers=headers).json()
    assert data == second.json()
    assert data["middle_name"] is None and data["city"] is None
    assert data["course"] == 3 and data["student_group"] == "ИС-01"
    assert data["report_settings"]["title_page"] is False
    assert data["report_settings"]["font_family"] == "Arial"
    assert data["report_settings"]["page_margins"] == {"top": 20, "right": 22, "bottom": 20, "left": 25}
    assert client.get(URL, headers=auth("ivan")).json()["first_name"] is None
    with session() as db:
        assert db.query(UserProfile).count() == 1


def test_profile_requires_authentication(profile_client):
    client, _ = profile_client
    assert client.get(URL).status_code == 401
    assert client.patch(URL, json={"course": 1}).status_code == 401
    assert client.get(URL, headers={"Authorization": "Bearer invalid"}).status_code == 401


@pytest.mark.parametrize("invalid", [
    {"user_id": "ivan"}, {"email": "new@example.org"}, {"role": "admin"},
    {"course": 0}, {"course": True}, {"first_name": "a" * 101},
    {"avatar_url": "file:///test"}, {"report_settings": {"page_margins": {"left": 45}}},
    {"report_settings": {"font_family": "Unknown"}}, {"report_settings": {"unknown": True}},
])
def test_bad_input_is_rejected(profile_client, invalid):
    client, _ = profile_client
    assert client.patch(URL, headers=auth("anna"), json=invalid).status_code == 422
