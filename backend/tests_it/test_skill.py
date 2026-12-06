import uuid

import pytest

API = "/api/v1/skills"


@pytest.fixture()
def skill(admin_client):
    name = f"pytest-skill-{uuid.uuid4().hex[:8]}"
    response = admin_client.post(f"{API}/", json={"name": name})
    assert response.status_code == 201, response.text
    data = response.json()
    yield data
    admin_client.delete(f"{API}/{data['id']}")


def test_get_skills_any_user(teacher):
    response = teacher["client"].get(f"{API}/")
    assert response.status_code == 200, response.text
    assert "data" in response.json()


def test_get_skills_requires_auth(client):
    response = client.get(f"{API}/")
    assert response.status_code == 401


def test_create_skill_positive(admin_client):
    name = f"pytest-skill-{uuid.uuid4().hex[:8]}"
    response = admin_client.post(f"{API}/", json={"name": f"  {name}  "})
    assert response.status_code == 201, response.text
    data = response.json()
    try:
        assert data["name"] == name
        assert "id" in data
    finally:
        admin_client.delete(f"{API}/{data['id']}")


def test_create_skill_duplicate_raises_400(admin_client, skill):
    response = admin_client.post(f"{API}/", json={"name": skill["name"]})
    assert response.status_code == 400


def test_create_skill_duplicate_case_insensitive(admin_client, skill):
    response = admin_client.post(f"{API}/", json={"name": skill["name"].upper()})
    assert response.status_code == 400


def test_create_skill_empty_name(admin_client):
    response = admin_client.post(f"{API}/", json={"name": "   "})
    assert response.status_code == 400


def test_create_skill_name_too_long(admin_client):
    response = admin_client.post(f"{API}/", json={"name": "x" * 65})
    assert response.status_code == 400


def test_create_skill_forbidden_for_teacher(teacher):
    response = teacher["client"].post(
        f"{API}/", json={"name": f"pytest-skill-{uuid.uuid4().hex[:8]}"}
    )
    assert response.status_code == 403


def test_delete_skill_positive(admin_client):
    name = f"pytest-skill-{uuid.uuid4().hex[:8]}"
    response = admin_client.post(f"{API}/", json={"name": name})
    assert response.status_code == 201, response.text
    skill_id = response.json()["id"]

    response = admin_client.delete(f"{API}/{skill_id}")
    assert response.status_code == 200, response.text
    assert response.json()["success"] is True

    response = admin_client.delete(f"{API}/{skill_id}")
    assert response.status_code == 404


def test_delete_skill_forbidden_for_teacher(teacher, skill):
    response = teacher["client"].delete(f"{API}/{skill['id']}")
    assert response.status_code == 403
