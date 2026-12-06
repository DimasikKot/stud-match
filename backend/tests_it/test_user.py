import uuid

import pytest
from fastapi.testclient import TestClient
from main import app

API = "/api/v1/users"


def _unique_email(prefix: str = "pytest-user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


@pytest.fixture()
def registered(admin_client, login):
    """Регистрирует нового пользователя и логинит его.

    После теста пользователь удаляется через API администратора.
    """
    email = _unique_email()
    password = "pytest-user-password"
    response = admin_client.post(
        f"{API}/register",
        json={"fullname": "Pytest User", "email": email, "password": password},
    )
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]

    test_client = login(email, password)
    yield {
        "client": test_client,
        "id": user_id,
        "email": email,
        "password": password,
    }
    admin_client.delete(f"{API}/{user_id}")


def test_login_positive(client, registered):
    response = client.post(
        f"{API}/login",
        json={"email": registered["email"], "password": registered["password"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["email"] == registered["email"]


def test_login_wrong_password(client, registered):
    response = client.post(
        f"{API}/login",
        json={"email": registered["email"], "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_login_unknown_email(client):
    response = client.post(
        f"{API}/login",
        json={"email": _unique_email("nobody"), "password": "password"},
    )
    assert response.status_code == 401


def test_register_duplicate_email(admin_client, registered):
    response = admin_client.post(
        f"{API}/register",
        json={
            "fullname": "Duplicate",
            "email": registered["email"],
            "password": "password123",
        },
    )
    assert response.status_code == 400


def test_register_forbidden_for_non_admin(registered):
    response = registered["client"].post(
        f"{API}/register",
        json={
            "fullname": "New User",
            "email": _unique_email(),
            "password": "password123",
        },
    )
    assert response.status_code == 403


def test_read_me_positive(registered):
    response = registered["client"].get(f"{API}/me")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == registered["id"]
    assert data["email"] == registered["email"]
    assert data["role"] == "teacher"


def test_read_me_requires_auth(client):
    response = client.get(f"{API}/me")
    assert response.status_code == 401


def test_list_users(admin_client, registered):
    response = admin_client.get(f"{API}/")
    assert response.status_code == 200, response.text
    ids = [user["id"] for user in response.json()["data"]]
    assert registered["id"] in ids


def test_list_users_any_authenticated(registered):
    response = registered["client"].get(f"{API}/")
    assert response.status_code == 200, response.text


def test_patch_user_positive(admin_client, registered):
    new_email = _unique_email("renamed")
    response = admin_client.patch(
        f"{API}/{registered['id']}",
        json={
            "fullname": "Новое Имя",
            "email": new_email,
            "skills_set": {"math": 0.5},
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["fullname"] == "Новое Имя"
    assert data["email"] == new_email
    assert data["skills_set"] == {"math": 0.5}


def test_patch_user_unknown_role(admin_client, registered):
    response = admin_client.patch(
        f"{API}/{registered['id']}",
        json={"role": "superuser"},
    )
    assert response.status_code == 400


def test_patch_user_duplicate_email(admin_client, registered, teacher):
    response = admin_client.patch(
        f"{API}/{registered['id']}",
        json={"email": teacher["email"]},
    )
    assert response.status_code == 400


def test_patch_user_forbidden_for_non_admin(registered):
    response = registered["client"].patch(
        f"{API}/{registered['id']}", json={"fullname": "Self"}
    )
    assert response.status_code == 403


def test_delete_user_positive(admin_client, login):
    email = _unique_email("todelete")
    response = admin_client.post(
        f"{API}/register",
        json={"fullname": "To Delete", "email": email, "password": "password123"},
    )
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]

    response = admin_client.delete(f"{API}/{user_id}")
    assert response.status_code == 200, response.text

    client = TestClient(app)
    response = client.post(
        f"{API}/login", json={"email": email, "password": "password123"}
    )
    assert response.status_code == 401


def test_change_password_positive(registered, login):
    client = registered["client"]
    response = client.patch(
        f"{API}/me/password",
        json={
            "old_password": registered["password"],
            "new_password": "new-password-1",
        },
    )
    assert response.status_code == 200, response.text

    response = client.patch(
        f"{API}/me/password",
        json={"old_password": registered["password"], "new_password": "other"},
    )
    assert response.status_code == 400

    new_client = login(registered["email"], "new-password-1")
    assert new_client.get(f"{API}/me").status_code == 200


def test_change_password_wrong_old(registered):
    response = registered["client"].patch(
        f"{API}/me/password",
        json={"old_password": "wrong", "new_password": "new-password-2"},
    )
    assert response.status_code == 400


def test_refresh_tokens_rotates(registered):
    client = registered["client"]
    old_refresh = client.cookies.get("refresh_token")
    assert old_refresh

    response = client.post(f"{API}/refresh")
    assert response.status_code == 200, response.text
    new_refresh = client.cookies.get("refresh_token")
    assert new_refresh and new_refresh != old_refresh

    client.cookies.set("refresh_token", old_refresh)
    response = client.post(f"{API}/refresh")
    assert response.status_code == 401


def test_refresh_without_token(client):
    response = client.post(f"{API}/refresh")
    assert response.status_code == 401


def test_logout_revokes_refresh(registered):
    client = registered["client"]
    refresh = client.cookies.get("refresh_token")
    assert refresh

    response = client.post(f"{API}/logout")
    assert response.status_code == 200, response.text

    client.cookies.set("refresh_token", refresh)
    response = client.post(f"{API}/refresh")
    assert response.status_code == 401
