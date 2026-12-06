import pytest

API = "/api/v1/projects"


@pytest.fixture()
def project(admin_client):
    response = admin_client.post(
        f"{API}/",
        json={
            "name": "Проект для тестов",
            "description": "Описание проекта",
            "constraints_set": {"a": 1},
            "skills_set": {"s": 2},
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    yield data
    admin_client.delete(f"{API}/{data['id']}")


def test_create_project_positive(admin_client):
    response = admin_client.post(
        f"{API}/",
        json={
            "name": "Новый проект",
            "description": "Описание",
            "constraints_set": {"city": "Москва"},
            "skills_set": {"python": 0.9},
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    try:
        assert data["name"] == "Новый проект"
        assert data["description"] == "Описание"
        assert data["constraints_set"] == {"city": "Москва"}
        assert data["skills_set"] == {"python": 0.9}
        assert "id" in data
    finally:
        admin_client.delete(f"{API}/{data['id']}")


def test_create_project_defaults_empty_sets(admin_client):
    response = admin_client.post(
        f"{API}/",
        json={"name": "Проект без наборов", "description": "Описание"},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    try:
        assert data["constraints_set"] == {}
        assert data["skills_set"] == {}
    finally:
        admin_client.delete(f"{API}/{data['id']}")


def test_create_project_name_too_long(admin_client):
    response = admin_client.post(
        f"{API}/",
        json={"name": "x" * 256, "description": "Описание"},
    )
    assert response.status_code == 400


def test_create_project_requires_auth(client):
    response = client.post(
        f"{API}/",
        json={"name": "Проект", "description": "Описание"},
    )
    assert response.status_code == 401


def test_get_project_positive(admin_client, project):
    response = admin_client.get(f"{API}/{project['id']}")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == project["id"]
    assert data["name"] == project["name"]
    assert data["constraints_set"] == {"a": 1}
    assert data["skills_set"] == {"s": 2}


def test_get_project_not_found(admin_client):
    response = admin_client.get(f"{API}/999999999")
    assert response.status_code == 404


def test_get_project_forbidden_for_other_user(admin_client, project, teacher):
    response = teacher["client"].get(f"{API}/{project['id']}")
    assert response.status_code == 403


def test_list_projects_returns_own(admin_client, project):
    response = admin_client.get(f"{API}/")
    assert response.status_code == 200, response.text
    ids = [item["id"] for item in response.json()["data"]]
    assert project["id"] in ids


def test_list_projects_search(admin_client, project):
    response = admin_client.get(f"{API}/", params={"search": "Проект для тестов"})
    assert response.status_code == 200, response.text
    names = [item["name"] for item in response.json()["data"]]
    assert project["name"] in names

    response = admin_client.get(f"{API}/", params={"search": "такого нет"})
    assert response.status_code == 200, response.text
    assert all("такого нет" not in item["name"] for item in response.json()["data"])


def test_update_project_positive(admin_client, project):
    response = admin_client.patch(
        f"{API}/{project['id']}",
        json={
            "name": "Обновлённый проект",
            "description": "Новое описание",
            "constraints_set": {"b": 2},
            "skills_set": {"k": 3},
            "model_version": "v2",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["name"] == "Обновлённый проект"
    assert data["description"] == "Новое описание"
    assert data["constraints_set"] == {"b": 2}
    assert data["skills_set"] == {"k": 3}
    assert data["model_version"] == "v2"


def test_update_project_forbidden_for_other_user(admin_client, project, teacher):
    response = teacher["client"].patch(
        f"{API}/{project['id']}",
        json={"name": "Чужое", "description": "Чужое"},
    )
    assert response.status_code == 403


def test_delete_project_positive(admin_client):
    response = admin_client.post(
        f"{API}/",
        json={"name": "Удаляемый проект", "description": "Описание"},
    )
    assert response.status_code == 200, response.text
    project_id = response.json()["id"]

    response = admin_client.delete(f"{API}/{project_id}")
    assert response.status_code == 200, response.text
    assert response.json()["success"] is True

    response = admin_client.get(f"{API}/{project_id}")
    assert response.status_code == 404


def test_delete_project_forbidden_for_other_user(admin_client, project, teacher):
    response = teacher["client"].delete(f"{API}/{project['id']}")
    assert response.status_code == 403
