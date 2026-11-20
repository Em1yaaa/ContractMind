from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.dependencies import DB, CurrentUser
from app.models import Notification
from app.services.notifications import mark_read, serialize, unread_count

router = APIRouter(tags=["通知"])


@router.get("/notifications")
def list_notifications(
    db: DB,
    user: CurrentUser,
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    filters = [Notification.user_id == user.id]
    if unread_only:
        filters.append(Notification.read_at.is_(None))
    total = db.scalar(select(func.count(Notification.id)).where(*filters)) or 0
    rows = db.scalars(
        select(Notification)
        .where(*filters)
        .order_by(Notification.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": [serialize(db, row) for row in rows],
        "total": total,
        "unread": unread_count(db, user.id),
        "page": page,
        "page_size": page_size,
    }


@router.post("/notifications/{notification_id}/read")
def read_one(notification_id: int, db: DB, user: CurrentUser):
    marked = mark_read(db, user.id, notification_id)
    db.commit()
    return {"ok": True, "marked": marked, "unread": unread_count(db, user.id)}


@router.post("/notifications/read-all")
def read_all(db: DB, user: CurrentUser):
    marked = mark_read(db, user.id)
    db.commit()
    return {"ok": True, "marked": marked, "unread": 0}
