import uuid

import pytest

API = "/api/v1/distributions"


@pytest.fixture()
def distribution(admin_client):
    name = f"pytest-distribution-{uuid.uuid4().hex[:8]}"
    response = admin_client.post(
        f"{API}/",
        json={"name": name, "selected_project_ids": [], "selected_student_ids": []},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    yield data
    admin_client.delete(f"{API}/{data['id']}")


def test_create_distribution_positive(admin_client):
    name = f"pytest-distribution-{uuid.uuid4().hex[:8]}"
    response = admin_client.post(f"{API}/", json={"name": name})
    assert response.status_code == 200, response.text
    data = response.json()
    try:
        assert data["name"] == name
        assert data["status"] == "not_started"
        assert "id" in data
    finally:
        admin_client.delete(f"{API}/{data['id']}")


def test_create_distribution_empty_name(admin_client):
    response = admin_client.post(f"{API}/", json={"name": "   "})
    assert response.status_code == 400


def test_create_distribution_requires_auth(client):
    response = client.post(f"{API}/", json={"name": "test"})
    assert response.status_code == 401


def test_get_distribution_positive(admin_client, distribution):
    response = admin_client.get(f"{API}/{distribution['id']}")
    assert response.status_code == 200, response.text
    assert response.json()["id"] == distribution["id"]


def test_get_distribution_not_found(admin_client):
    response = admin_client.get(f"{API}/999999999")
    assert response.status_code == 404


def test_list_distributions(admin_client, distribution):
    response = admin_client.get(f"{API}/")
    assert response.status_code == 200, response.text
    ids = [item["id"] for item in response.json()["data"]]
    assert distribution["id"] in ids


def test_update_distribution_positive(admin_client, distribution):
    new_name = f"pytest-renamed-{uuid.uuid4().hex[:8]}"
    response = admin_client.patch(
        f"{API}/{distribution['id']}", json={"name": new_name}
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == new_name


def test_update_distribution_not_found(admin_client):
    response = admin_client.patch(f"{API}/999999999", json={"name": "x"})
    assert response.status_code == 404


def test_delete_distribution_positive(admin_client):
    name = f"pytest-distribution-{uuid.uuid4().hex[:8]}"
    response = admin_client.post(f"{API}/", json={"name": name})
    assert response.status_code == 200, response.text
    distribution_id = response.json()["id"]

    response = admin_client.delete(f"{API}/{distribution_id}")
    assert response.status_code == 200, response.text

    response = admin_client.get(f"{API}/{distribution_id}")
    assert response.status_code == 404


def test_distribution_forbidden_for_other_user(admin_client, distribution, teacher):
    response = teacher["client"].get(f"{API}/{distribution['id']}")
    assert response.status_code == 404
