import pytest

from app.core.security import create_access_token


TEACHERS = "/users/me/teachers"
SUBJECTS = "/users/me/subjects"


def auth(uid):
    return {"Authorization": "Bearer " + create_access_token(uid, uid + "@example.org")}


def test_academic_links(profile_client):
    client, _ = profile_client
    client.headers.update(auth("anna"))
    a, b = [client.post(TEACHERS, json={"full_name": name, "position": "Доцент"}).json()["id"]
            for name in ("Иванов И. И.", "Петров П. П.")]
    teacher = client.patch(f"{TEACHERS}/{a}", json={"department": " ИТ "}).json()
    assert teacher["position"] == "Доцент" and teacher["department"] == "ИТ"
    first = client.post(SUBJECTS, json={"name": " Физика ", "teacher_ids": [a, b, a]})
    assert first.status_code == 201 and first.json()["name"] == "Физика"
    url = SUBJECTS + "/" + first.json()["id"]
    second = client.post(SUBJECTS, json={"name": "Математика", "teacher_ids": [a]}).json()
    assert client.patch(url, json={"name": "Оптика"}).json()["teacher_ids"] == sorted([a, b])
    assert client.delete(f"{TEACHERS}/{a}").status_code == 204
    assert {s["name"]: s["teacher_ids"] for s in client.get(SUBJECTS).json()} == {
        "Оптика": [b], "Математика": [],
    }
    assert client.patch(url, json={"teacher_ids": []}).json()["teacher_ids"] == []
    assert client.patch(url, json={"teacher_ids": [b]}).json()["teacher_ids"] == [b]
    assert client.delete(url).status_code == 204
    assert [t["id"] for t in client.get(TEACHERS).json()] == [b]
    assert client.get(SUBJECTS).json()[0]["id"] == second["id"]


def test_private_records(profile_client):
    client, _ = profile_client
    client.headers.update(auth("anna"))
    teacher = client.post(TEACHERS, json={"full_name": "Иванов"}).json()
    subject = client.post(SUBJECTS, json={"name": "Физика"}).json()
    client.headers.update(auth("ivan"))
    for path, item, key in [(TEACHERS, teacher, "full_name"), (SUBJECTS, subject, "name")]:
        assert client.get(path).json() == []
        url = path + "/" + item["id"]
        assert client.patch(url, json={key: "x"}).status_code == 404
        assert client.delete(url).status_code == 404
    invalid = {"name": "x", "teacher_ids": [teacher["id"]]}
    assert client.post(SUBJECTS, json=invalid).status_code == 404
    own = client.post(SUBJECTS, json={"name": "y"}).json()
    assert client.patch(SUBJECTS + "/" + own["id"], json=invalid).status_code == 404
    assert client.get(SUBJECTS).json() == [own]


@pytest.mark.parametrize("path,data", [
    (TEACHERS, {"full_name": "  "}),
    (TEACHERS, {"full_name": None}),
    (TEACHERS, {"full_name": "Иванов", "user_id": "ivan"}),
    (SUBJECTS, {"name": " "}),
    (SUBJECTS, {"name": None}),
    (SUBJECTS, {"name": "x", "teacher_ids": None}),
])
def test_academic_validation(profile_client, path, data):
    client, _ = profile_client
    assert client.get(path).status_code == 401
    assert client.post(path, headers=auth("anna"), json=data).status_code == 422
    assert client.patch(path + "/missing", headers=auth("anna"), json=data).status_code == 422
