from app.core.config import settings
from app.core.database import get_db
from app.core.db import UserDB
from app.services import user as user_service
from app.services.get_redis import get_redis
from app.services.get_user import get_current_user, refresh_cookie_scheme, require_admin
from app.services.masking import display_person_name, mask_email
from fastapi import (
    APIRouter,
    Depends,
    Response,
    Security,
    status,
)
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from redis import Redis

router = APIRouter(prefix="/users", tags=["Users"])


class UserRequest(BaseModel):
    fullname: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    fullname: str
    email: str
    role: str
    skills_set: dict
    model_version: str

    @field_validator("fullname")
    def mask_fullname(cls, value):
        return display_person_name(value)

    @field_validator("email")
    def mask_email_field(cls, value):
        return mask_email(value)


class UpdateUserRequest(BaseModel):
    fullname: str | None = None
    email: EmailStr | None = None
    role: str | None = None
    skills_set: dict | None = None


class UserListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    fullname: str
    email: str
    role: str
    has_empty_profile: bool = False

    @field_validator("fullname")
    def mask_fullname(cls, value):
        return display_person_name(value)

    @field_validator("email")
    def mask_email_field(cls, value):
        return mask_email(value)


class UserListResponse(BaseModel):
    data: list[UserListItemResponse]


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=1)


ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"

COOKIE_OPTIONS = {
    "httponly": settings.COOKIE_HTTPONLY,
    "secure": settings.COOKIE_SECURE,
    "samesite": settings.COOKIE_SAMESITE,
}


def _set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    response.set_cookie(
        ACCESS_COOKIE,
        access,
        max_age=settings.USER_JWT_ACCESS_TOKEN_EXPIRATION_HOURS * 3600,
        **COOKIE_OPTIONS,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh,
        max_age=settings.USER_JWT_REFRESH_TOKEN_EXPIRATION_HOURS * 3600,
        **COOKIE_OPTIONS,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        ACCESS_COOKIE,
        **COOKIE_OPTIONS,
    )
    response.delete_cookie(
        REFRESH_COOKIE,
        **COOKIE_OPTIONS,
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def register(user_in: UserRequest, db: Session = Depends(get_db)):
    """Создаёт преподавателя. Доступно только администратору."""
    user = user_service.register_user(
        db, user_in.fullname, user_in.email, user_in.password
    )
    return UserResponse.model_validate(user)


@router.get(
    "/", response_model=UserListResponse, dependencies=[Depends(get_current_user)]
)
def list_users(db: Session = Depends(get_db)):
    users = user_service.fetch_users(db)
    return UserListResponse(
        data=[
            UserListItemResponse(
                id=user.id,
                fullname=user.fullname,
                email=user.email,
                role=user.role,
                has_empty_profile=not user.skills_set,
            )
            for user in users
        ]
    )


@router.post("/login", response_model=UserResponse)
def login(
    response: Response,
    user_in: LoginRequest,
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    user = user_service.authenticate_user(db, user_in.email, user_in.password)

    access_token, refresh_token = user_service.issue_auth_tokens(user, redis)

    # Устанавливаем куки
    _set_auth_cookies(response, access_token, refresh_token)

    return UserResponse.model_validate(user)


@router.post("/refresh")
def refresh_tokens(
    response: Response,
    refresh_token: str | None = Security(refresh_cookie_scheme),
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    access_token, new_refresh_token = user_service.rotate_auth_tokens(
        db, redis, refresh_token
    )

    # Устанавливаем новые куки
    _set_auth_cookies(response, access_token, new_refresh_token)

    return {"message": "Token refreshed"}


@router.post("/logout")
def logout(
    response: Response,
    refresh_token: str | None = Security(refresh_cookie_scheme),
    redis: Redis = Depends(get_redis),
):
    # Отзываем refresh-токен, если он есть
    user_service.revoke_refresh_token(redis, refresh_token)

    # Удаляем куки
    _clear_auth_cookies(response)
    return {"message": "Logged out"}


@router.patch("/{user_id}", response_model=UserResponse)
def patch_user(
    user_id: int,
    request: UpdateUserRequest,
    db: Session = Depends(get_db),
    _: UserDB = Depends(require_admin),
):
    """Обновляет профиль пользователя. Доступно только администратору."""
    user = user_service.update_user_by_id(
        db=db,
        user_id=user_id,
        fullname=request.fullname,
        email=request.email,
        role=request.role,
        skills_set=request.skills_set,
    )
    return UserResponse.model_validate(user)


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: UserDB = Depends(require_admin),
):
    """Удаляет пользователя. Доступно только администратору. Первого администратора удалить нельзя."""
    user_service.delete_user_by_id(db=db, user_id=user_id)
    return {"message": "Пользователь удалён"}


@router.get("/me", response_model=UserResponse)
def read_me(current_user: UserDB = Depends(get_current_user)):
    return current_user


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: UserDB = Depends(get_current_user),
):
    """Отдаёт полный профиль пользователя по id."""
    user = user_service.fetch_user_by_id(db, user_id)
    return UserResponse.model_validate(user)


@router.patch("/me/password")
def patch_my_password(
    request: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    user_service.change_password(
        db, current_user, request.old_password, request.new_password
    )
    return {"message": "Password changed"}
