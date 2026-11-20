import secrets

from fastapi import APIRouter, Query, Request
from sqlalchemy import func, select

from app.api.dependencies import DB, AdminUser
from app.core.errors import AppError
from app.core.security import hasher
from app.core.workflow import ROLE_LABELS, ROLES
from app.models import AuditLog, Contract, ContractBusinessResponse, ContractReview, User
from app.repositories.contracts import serialize
from app.schemas.workflow import PasswordReset, UserCreate, UserUpdate
from app.services.audit import record_audit

router = APIRouter(tags=["用户与审计"])


def user_payload(user: User) -> dict:
    return {
        **serialize(user, exclude={"password_hash"}),
        "role_label": ROLE_LABELS.get(user.role, user.role),
    }


def active_admin_count(db, exclude_id: int | None = None) -> int:
    query = select(func.count(User.id)).where(User.role == "ADMIN", User.enabled.is_(True))
    if exclude_id is not None:
        query = query.where(User.id != exclude_id)
    return int(db.scalar(query) or 0)


@router.get("/users")
def list_users(
    db: DB,
    user: AdminUser,
    q: str = Query("", max_length=80),
    role: str | None = None,
    enabled: bool | None = None,
):
    filters = []
    if q:
        filters.append(User.username.contains(q, autoescape=True))
    if role:
        if role not in ROLES:
            raise AppError("INVALID_ROLE", "角色不存在", 422)
        filters.append(User.role == role)
    if enabled is not None:
        filters.append(User.enabled.is_(enabled))
    rows = db.scalars(select(User).where(*filters).order_by(User.id))
    counts = dict(
        db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all()
    )
    return {
        "items": [user_payload(row) for row in rows],
        "roles": [{"code": code, "label": ROLE_LABELS[code]} for code in ROLES],
        "counts": counts,
    }


@router.post("/users", status_code=201)
def create_user(body: UserCreate, request: Request, db: DB, user: AdminUser):
    if body.role not in ROLES:
        raise AppError("INVALID_ROLE", "角色不存在", 422)
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise AppError("USERNAME_EXISTS", "登录名已存在", 409)
    created = User(
        username=body.username,
        password_hash=hasher.hash(body.password),
        display_name=body.display_name,
        role=body.role,
        enabled=True,
    )
    db.add(created)
    db.flush()
    record_audit(
        db,
        user,
        "USER_CREATE",
        target_type="user",
        target_id=created.id,
        detail={"username": created.username, "role": created.role},
        request=request,
    )
    db.commit()
    return user_payload(created)


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, request: Request, db: DB, user: AdminUser):
    target = db.get(User, user_id)
    if not target:
        raise AppError("NOT_FOUND", "用户不存在", 404)
    changes: dict = {}
    if body.display_name is not None and body.display_name != target.display_name:
        changes["display_name"] = body.display_name
        target.display_name = body.display_name
    if body.role is not None and body.role != target.role:
        if body.role not in ROLES:
            raise AppError("INVALID_ROLE", "角色不存在", 422)
        if target.role == "ADMIN" and body.role != "ADMIN" and active_admin_count(db, target.id) == 0:
            raise AppError("LAST_ADMIN", "必须保留至少一名启用的管理员", 409)
        changes["role"] = body.role
        target.role = body.role
    if body.enabled is not None and body.enabled != target.enabled:
        if target.id == user.id and not body.enabled:
            raise AppError("SELF_DISABLE", "不能禁用当前登录账号", 409)
        if target.role == "ADMIN" and not body.enabled and active_admin_count(db, target.id) == 0:
            raise AppError("LAST_ADMIN", "必须保留至少一名启用的管理员", 409)
        changes["enabled"] = body.enabled
        target.enabled = body.enabled
    if changes:
        record_audit(
            db,
            user,
            "USER_UPDATE",
            target_type="user",
            target_id=target.id,
            detail={"username": target.username, **changes},
            request=request,
        )
    db.commit()
    return user_payload(target)


@router.post("/users/{user_id}/reset-password")
def reset_password(
    user_id: int, body: PasswordReset, request: Request, db: DB, user: AdminUser
):
    target = db.get(User, user_id)
    if not target:
        raise AppError("NOT_FOUND", "用户不存在", 404)
    password = body.password or secrets.token_urlsafe(12)
    target.password_hash = hasher.hash(password)
    record_audit(
        db,
        user,
        "USER_PASSWORD_RESET",
        target_type="user",
        target_id=target.id,
        detail={"username": target.username, "generated": body.password is None},
        request=request,
    )
    db.commit()
    return {
        "ok": True,
        "username": target.username,
        # Returned exactly once so the administrator can hand it over securely.
        "password": password,
    }


@router.delete("/users/{user_id}")
def delete_user(user_id: int, request: Request, db: DB, user: AdminUser):
    target = db.get(User, user_id)
    if not target:
        raise AppError("NOT_FOUND", "用户不存在", 404)
    if target.id == user.id:
        raise AppError("SELF_DELETE", "不能删除当前登录账号", 409)
    if target.role == "ADMIN" and active_admin_count(db, target.id) == 0:
        raise AppError("LAST_ADMIN", "必须保留至少一名启用的管理员", 409)
    if db.scalar(select(func.count(Contract.id)).where(Contract.owner_id == target.id)):
        raise AppError("USER_HAS_CONTRACTS", "该账号名下有合同记录，请先停用账号以保留历史", 409)
    if db.scalar(
        select(func.count(ContractReview.id)).where(ContractReview.reviewer_id == target.id)
    ) or db.scalar(
        select(func.count(ContractBusinessResponse.id)).where(
            ContractBusinessResponse.responded_by_id == target.id
        )
    ):
        raise AppError("USER_HAS_RECORDS", "该账号存在审核或协商记录，请先停用账号以保留历史", 409)
    record_audit(
        db,
        user,
        "USER_DELETE",
        target_type="user",
        target_id=target.id,
        detail={"username": target.username, "role": target.role},
        request=request,
    )
    db.delete(target)
    db.commit()
    return {"ok": True}


@router.get("/audit-logs")
def audit_logs(
    db: DB,
    user: AdminUser,
    action: str | None = None,
    target_type: str | None = None,
    actor: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if target_type:
        filters.append(AuditLog.target_type == target_type)
    if actor:
        filters.append(AuditLog.actor_name.contains(actor, autoescape=True))
    total = db.scalar(select(func.count(AuditLog.id)).where(*filters)) or 0
    rows = db.scalars(
        select(AuditLog)
        .where(*filters)
        .order_by(AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for row in rows:
        item = serialize(row)
        if row.target_type == "contract" and row.target_id:
            item["contract_name"] = db.scalar(
                select(Contract.name).where(Contract.id == row.target_id)
            ) or ""
        items.append(item)
    actions = [
        row[0] for row in db.execute(select(AuditLog.action).distinct().order_by(AuditLog.action))
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "actions": actions,
    }
