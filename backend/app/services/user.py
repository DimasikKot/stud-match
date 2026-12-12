import uuid
from datetime import timedelta

from app.core.config import settings
from app.core.db import UserDB, UserRole
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from fastapi import HTTPException, status
from sqlalchemy import case
from sqlalchemy.orm import Session, load_only

from redis import Redis


def register_user(db: Session, fullname: str, email: str, password: str) -> UserDB:
    existing = db.query(UserDB.id).filter(UserDB.email == email).first() is not None
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    user = UserDB(
        fullname=fullname,
        email=email,
        hashed_password=hash_password(password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def fetch_users(db: Session) -> list[UserDB]:
    return (
        db.query(UserDB)
        .options(
            load_only(
                UserDB.id,
                UserDB.fullname,
                UserDB.email,
                UserDB.role,
                UserDB.skills_set,
            )
        )
        .order_by(
            case((UserDB.role == UserRole.ADMIN, 0), else_=1),
            UserDB.id,
        )
        .all()
    )


def fetch_user_by_id(db: Session, user_id: int) -> UserDB:
    user = (
        db.query(UserDB)
        .filter(UserDB.id == user_id)
        .options(
            load_only(
                UserDB.id,
                UserDB.fullname,
                UserDB.email,
                UserDB.role,
                UserDB.skills_set,
                UserDB.model_version,
            )
        )
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден",
        )
    return user


def update_user_by_id(
    db: Session,
    user_id: int,
    fullname: str | None = None,
    email: str | None = None,
    role: str | None = None,
    skills_set: dict | None = None,
) -> UserDB:
    user = fetch_user_by_id(db, user_id)

    if email is not None and email != user.email:
        existing = db.query(UserDB.id).filter(UserDB.email == email).first() is not None
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )
        user.email = email

    if fullname is not None:
        user.fullname = fullname

    if role is not None:
        try:
            user.role = UserRole(role)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Неизвестная роль: {role}",
            )

        if user.role != UserRole.ADMIN:
            first_admin = (
                db.query(UserDB)
                .filter(UserDB.role == UserRole.ADMIN)
                .options(load_only(UserDB.id, UserDB.role))
                .order_by(UserDB.id)
                .first()
            )
            if first_admin and first_admin.id == user.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Первому администратору нельзя изменить роль",
                )

    if skills_set is not None:
        user.skills_set = skills_set

    db.commit()
    db.refresh(user)
    return user


def delete_user_by_id(db: Session, user_id: int) -> None:
    user = fetch_user_by_id(db, user_id)

    if user.role == UserRole.ADMIN:
        first_admin = (
            db.query(UserDB)
            .filter(UserDB.role == UserRole.ADMIN)
            .options(load_only(UserDB.id, UserDB.role))
            .order_by(UserDB.id)
            .first()
        )
        if first_admin and first_admin.id == user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Первого администратора нельзя удалить",
            )

    db.delete(user)
    db.commit()


def change_password(
    db: Session, user: UserDB, old_password: str, new_password: str
) -> None:
    if not verify_password(old_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect password",
        )
    user.hashed_password = hash_password(new_password)
    db.commit()


def authenticate_user(db: Session, email: str, password: str) -> UserDB:
    user = db.query(UserDB).filter(UserDB.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return user


def _store_refresh_jti(redis: Redis, user_id: int, jti: str) -> None:
    # Сохраняем jti в Redis (с TTL, равным времени жизни refresh-токена)
    redis.set(
        f"refresh:{jti}",
        str(user_id),
        ex=timedelta(hours=settings.USER_JWT_REFRESH_TOKEN_EXPIRATION_HOURS),
    )


def issue_auth_tokens(user: UserDB, redis: Redis) -> tuple[str, str]:
    """Создаёт access + refresh токены и сохраняет jti refresh-токена в Redis."""
    access_token = create_access_token(user.id)

    jti = str(uuid.uuid4())
    refresh_token = create_refresh_token(user.id, jti)
    _store_refresh_jti(redis, user.id, jti)

    return access_token, refresh_token


# Атомарно читает и удаляет jti, чтобы параллельные запросы
# не смогли использовать один refresh токен одновременно
_CONSUME_JTI_LUA = """
local value = redis.call('GET', KEYS[1])
if value then
    redis.call('DEL', KEYS[1])
end
return value
"""


def rotate_auth_tokens(
    db: Session, redis: Redis, refresh_token: str | None
) -> tuple[str, str]:
    """Проверяет refresh-токен, ротирует его и возвращает новую пару токенов."""
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing",
        )

    payload = decode_refresh_token(refresh_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user_id = payload.get("sub")
    jti = payload.get("jti")
    if not user_id or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    # Атомарно забираем jti: повторное использование токена
    # или параллельный запрос получат 401
    stored_user_id = redis.eval(_CONSUME_JTI_LUA, 1, f"refresh:{jti}")
    if stored_user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token revoked or reuse detected",
        )

    # Проверяем, что пользователь существует
    user = (
        db.query(UserDB)
        .filter(UserDB.id == int(user_id))
        .options(load_only(UserDB.id))
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return issue_auth_tokens(user, redis)


def revoke_refresh_token(redis: Redis, refresh_token: str | None) -> None:
    """Отзывает refresh-токен (удаляет его jti из Redis)."""
    if refresh_token:
        payload = decode_refresh_token(refresh_token)
        if payload and payload.get("jti"):
            redis.delete(f"refresh:{payload['jti']}")
