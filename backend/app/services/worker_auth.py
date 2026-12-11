import hmac

from fastapi import Header, HTTPException


def require_worker_token(expected_token: str):
    """Возвращает dependency, проверяющую Bearer-токен воркера.

    Используется для /internal-эндпоинтов, доступных воркерам
    из глобальной сети."""

    async def dependency(authorization: str | None = Header(default=None)):
        token = None
        if authorization and authorization.startswith("Bearer "):
            token = authorization.removeprefix("Bearer ").strip()
        if (
            not expected_token
            or not token
            or not hmac.compare_digest(token, expected_token)
        ):
            raise HTTPException(status_code=401, detail="Unauthorized")

    return dependency
