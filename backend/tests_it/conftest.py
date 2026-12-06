import os
import uuid
from pathlib import Path

import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import text

_env_file = Path(__file__).resolve().parents[2] / ".env"
if _env_file.exists():
    for _key, _value in dotenv_values(_env_file).items():
        if _value is not None:
            os.environ.setdefault(_key, _value)

# TestClient ходит по http://testserver, secure-куки не отправляются
os.environ["COOKIE_SECURE"] = "false"

# Дефолты на случай отсутствия .env: импорты приложения не должны падать,
# инфраструктурная проверка ниже пропустит тесты.
os.environ.setdefault("RUSTFS_URL", "http://localhost:9000")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_PORT", "5400")
os.environ.setdefault("POSTGRES_USER", "postgres")
os.environ.setdefault("POSTGRES_PASSWORD", "postgres")
os.environ.setdefault("POSTGRES_DB", "studmatch")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6300")
os.environ.setdefault("REDIS_PASSWORD", "password")
os.environ.setdefault("KAFKA_HOST", "localhost")
os.environ.setdefault("KAFKA_PORT", "9900")

from app.core.database import SessionLocal, engine
from app.core.db import UserDB, UserRole
from app.services.auth import hash_password
from app.services.get_redis import get_redis
from main import app

API_PREFIX = "/api/v1"


@pytest.fixture(scope="session", autouse=True)
def _infra_available():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        get_redis().ping()
    except Exception as exc:
        pytest.skip(f"Инфраструктура недоступна, интеграционные тесты пропущены: {exc}")


@pytest.fixture()
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(scope="session")
def admin():
    session = SessionLocal()
    email = f"pytest-admin-{uuid.uuid4().hex[:8]}@example.com"
    password = "pytest-admin-password"
    user = UserDB(
        fullname="Pytest Admin",
        email=email,
        hashed_password=hash_password(password),
        role=UserRole.ADMIN,
    )
    session.add(user)
    session.commit()
    user_id = user.id
    session.close()
    return {"id": user_id, "email": email, "password": password}


def _login(email: str, password: str) -> TestClient:
    test_client = TestClient(app)
    response = test_client.post(
        f"{API_PREFIX}/users/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return test_client


@pytest.fixture()
def login():
    return _login


@pytest.fixture()
def admin_client(admin):
    return _login(admin["email"], admin["password"])


@pytest.fixture()
def teacher(admin_client):
    """Создаёт пользователя с ролью teacher через API и логинит его.

    После теста пользователь удаляется через API администратора.
    """
    email = f"pytest-teacher-{uuid.uuid4().hex[:8]}@example.com"
    password = "pytest-teacher-password"
    response = admin_client.post(
        f"{API_PREFIX}/users/register",
        json={
            "fullname": "Pytest Teacher",
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]

    test_client = _login(email, password)
    yield {"client": test_client, "id": user_id, "email": email, "password": password}

    admin_client.delete(f"{API_PREFIX}/users/{user_id}")
