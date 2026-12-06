import uuid

import pytest

API = "/api/v1/students"


def uuid_suffix() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture()
def student(admin_client):
    fullname = f"Тестов Тест Тестович {uuid_suffix()}"
    response = admin_client.post(f"{API}/", json={"fullname": fullname})
    assert response.status_code == 200, response.text
    data = response.json()
    yield data
    admin_client.delete(f"{API}/{data['id']}")


def test_create_student_positive(admin_client):
    fullname = f"Созданов Создан Созданович {uuid_suffix()}"
    response = admin_client.post(f"{API}/", json={"fullname": fullname})
    assert response.status_code == 200, response.text
    data = response.json()
    try:
        assert data["fullname"] == fullname
        assert data["skills_set"] == {}
        assert "id" in data
    finally:
        admin_client.delete(f"{API}/{data['id']}")


def test_create_student_forbidden_for_teacher(teacher):
    response = teacher["client"].post(
        f"{API}/", json={"fullname": f"X {uuid_suffix()}"}
    )
    assert response.status_code == 403


def test_get_student_positive(admin_client, student):
    response = admin_client.get(f"{API}/{student['id']}")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == student["id"]
    assert data["fullname"] == student["fullname"]
    assert data["files"] == []


def test_get_student_not_found(admin_client):
    response = admin_client.get(f"{API}/999999999")
    assert response.status_code == 404


def test_list_students_returns_created(admin_client, student):
    response = admin_client.get(f"{API}/")
    assert response.status_code == 200, response.text
    ids = [item["id"] for item in response.json()["data"]]
    assert student["id"] in ids


def test_list_students_search(admin_client, student):
    response = admin_client.get(f"{API}/", params={"search": student["fullname"][:20]})
    assert response.status_code == 200, response.text
    fullnames = [item["fullname"] for item in response.json()["data"]]
    assert student["fullname"] in fullnames


def test_update_student_positive(admin_client, student):
    new_fullname = f"Переименов Переимен Петрович {uuid_suffix()}"
    response = admin_client.patch(
        f"{API}/{student['id']}",
        json={
            "fullname": new_fullname,
            "skills_set": {"python": 0.8},
            "model_version": "v2",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["fullname"] == new_fullname
    assert data["skills_set"] == {"python": 0.8}
    assert data["model_version"] == "v2"


def test_update_student_not_found(admin_client):
    response = admin_client.patch(f"{API}/999999999", json={"fullname": "Кто-то"})
    assert response.status_code == 404


def test_delete_student_positive(admin_client):
    fullname = f"Удаляемов Удаляем Удаляемович {uuid_suffix()}"
    response = admin_client.post(f"{API}/", json={"fullname": fullname})
    assert response.status_code == 200, response.text
    student_id = response.json()["id"]

    response = admin_client.delete(f"{API}/{student_id}")
    assert response.status_code == 200, response.text
    assert response.json()["success"] is True

    response = admin_client.get(f"{API}/{student_id}")
    assert response.status_code == 404
