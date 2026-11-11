import threading
import time
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from app.api.dependencies import DB, CurrentUser
from app.core.errors import AppError
from app.core.security import create_access_token, decode_token, hasher
from app.models import RevokedToken, User
from app.models.entities import utcnow
from app.repositories.contracts import serialize
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["认证"])
attempts: dict[str, list[float]] = defaultdict(list)
lock = threading.Lock()
dummy_hash = hasher.hash("dummy-account-verification")


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


@router.post("/login")
def login(body: LoginBody, request: Request, db: DB):
    host = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with lock:
        attempts[host] = [t for t in attempts[host] if now - t < 60]
        if len(attempts[host]) >= 12:
            raise AppError("LOGIN_RATE_LIMIT", "登录尝试过于频繁，请一分钟后重试", 429)
        attempts[host].append(now)
    user = db.scalar(select(User).where(User.username == body.username))
    valid = hasher.verify(body.password, user.password_hash if user else dummy_hash)
    if not user or not valid or not user.enabled:
        raise AppError("UNAUTHORIZED", "用户名或密码错误", 401)
    with lock:
        attempts.pop(host, None)
    user.last_login_at = utcnow()
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < utcnow()))
    record_audit(
        db,
        user,
        "LOGIN",
        target_type="user",
        target_id=user.id,
        detail={"role": user.role},
        request=request,
    )
    db.commit()
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": serialize(user, exclude={"password_hash"}),
    }


@router.get("/me")
def me(user: CurrentUser):
    return serialize(user, exclude={"password_hash"})


@router.post("/logout")
def logout(request: Request, db: DB, user: CurrentUser):
    token = request.headers.get("authorization", "").split(" ", 1)[-1]
    payload = decode_token(token)
    db.add(
        RevokedToken(
            jti=payload["jti"],
            expires_at=datetime.fromtimestamp(payload["exp"], timezone.utc).replace(tzinfo=None),
        )
    )
    db.commit()
    return {"ok": True}
