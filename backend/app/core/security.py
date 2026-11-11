import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models import RevokedToken, User

hasher = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


@lru_cache
def secret_key() -> str:
    settings = get_settings()
    if settings.jwt_secret_key:
        if len(settings.jwt_secret_key) < 32:
            raise RuntimeError("JWT_SECRET_KEY must have at least 32 characters")
        return settings.jwt_secret_key
    path = settings.storage_root / ".jwt-secret"
    # Exclusive creation preserves a single key under concurrent startup.
    try:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    return path.read_text(encoding="utf-8").strip()


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user.id),
            "jti": secrets.token_hex(16),
            "iat": now,
            "exp": now + timedelta(minutes=get_settings().access_token_expire_minutes),
        },
        secret_key(),
        algorithm="HS256",
    )


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(
            token, secret_key(), algorithms=["HS256"], options={"require": ["exp", "sub", "jti"]}
        )
        int(payload["sub"])
        return payload
    except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
        raise AppError("UNAUTHORIZED", "登录已失效，请重新登录", 401) from exc


def current_user(
    auth: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if not auth:
        raise AppError("UNAUTHORIZED", "请先登录", 401)
    payload = decode_token(auth.credentials)
    if db.scalar(select(RevokedToken.id).where(RevokedToken.jti == payload["jti"])):
        raise AppError("UNAUTHORIZED", "登录已退出", 401)
    user = db.get(User, int(payload["sub"]))
    if not user or not user.enabled:
        raise AppError("UNAUTHORIZED", "账号不可用", 401)
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "ADMIN":
        raise AppError("FORBIDDEN", "此操作需要管理员权限", 403)
    return user


def require_roles(*roles: str):
    """Dependency factory enforcing one of the given roles on the backend."""

    def dependency(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise AppError("FORBIDDEN", "当前角色无权执行此操作", 403)
        return user

    return dependency
