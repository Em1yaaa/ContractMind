"""In-app notifications for contract collaboration events."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Notification, User
from app.models.entities import utcnow
from app.services.timezone import project_isoformat

TYPE_LABELS = {
    "CONTRACT_PASSED": "合同审核通过",
    "CONTRACT_REJECTED": "合同不予签署",
    "CONTRACT_REVISION_REQUIRED": "合同需要修改",
    "CONTRACT_SUPPLEMENT_REQUIRED": "合同需要补充材料",
    "BUSINESS_AGREED": "业务确认协商一致",
    "BUSINESS_UPLOADED": "业务上传对方版本",
    "BUSINESS_NEED_MORE": "业务反馈仍需修改",
    "CONTRACT_RESUBMITTED": "合同提交新版本",
}


def notify(
    db: Session,
    user_ids,
    *,
    type: str,
    title: str,
    body: str = "",
    contract_id: int | None = None,
    actor: User | None = None,
) -> int:
    created = 0
    seen: set[int] = set()
    for user_id in user_ids:
        if not user_id or user_id in seen:
            continue
        seen.add(user_id)
        db.add(
            Notification(
                user_id=user_id,
                actor_id=actor.id if actor else None,
                type=type,
                title=title[:160],
                body=body[:2000],
                contract_id=contract_id,
            )
        )
        created += 1
    return created


def active_user_ids(db: Session, roles: tuple[str, ...]) -> list[int]:
    rows = db.scalars(
        select(User.id).where(User.role.in_(roles), User.enabled.is_(True))
    )
    return list(rows)


def serialize(db: Session, row: Notification) -> dict:
    actor = db.get(User, row.actor_id) if row.actor_id else None
    return {
        "id": row.id,
        "type": row.type,
        "type_label": TYPE_LABELS.get(row.type, row.type),
        "title": row.title,
        "body": row.body,
        "contract_id": row.contract_id,
        "actor_name": actor.display_name if actor else "",
        "read": row.read_at is not None,
        "read_at": project_isoformat(row.read_at) if row.read_at else None,
        "created_at": project_isoformat(row.created_at),
    }


def unread_count(db: Session, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id, Notification.read_at.is_(None)
            )
        )
        or 0
    )


def mark_read(db: Session, user_id: int, notification_id: int | None = None) -> int:
    query = select(Notification).where(
        Notification.user_id == user_id, Notification.read_at.is_(None)
    )
    if notification_id is not None:
        query = query.where(Notification.id == notification_id)
    rows = list(db.scalars(query))
    for row in rows:
        row.read_at = utcnow()
    return len(rows)
