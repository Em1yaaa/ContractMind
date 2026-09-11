import json

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import User
from app.services.evaluation import run_demo_evaluation

if __name__ == "__main__":
    with SessionLocal() as db:
        user_id = db.scalar(select(User.id).where(User.username == get_settings().demo_admin_username))
    if not user_id:
        raise SystemExit("Run migrations and seed first")
    evaluation = run_demo_evaluation(user_id)
    print(
        json.dumps(
            {"synthetic": True, "sample_count": evaluation.sample_count, "metrics": evaluation.metrics},
            ensure_ascii=False,
            indent=2,
        )
    )
