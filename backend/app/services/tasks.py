from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.llm.base import BaseLLMProvider
from app.llm.factory import LLMFactory
from app.llm.prompts import VERSION
from app.models import Contract, ReviewTask


def create_review_task(
    db: Session, contract: Contract, provider: BaseLLMProvider | None = None
) -> tuple[ReviewTask, bool]:
    """Create a review task, or return the task already running for this version.

    Returning the in-flight task keeps ``POST /review`` idempotent, which matters
    because uploads may start the AI pre-review automatically.
    """
    running = db.scalar(
        select(ReviewTask)
        .where(
            ReviewTask.contract_id == contract.id, ReviewTask.status.in_(["PENDING", "RUNNING"])
        )
        .order_by(ReviewTask.id.desc())
    )
    if running:
        return running, False
    update_result = db.execute(
        update(Contract)
        .where(Contract.id == contract.id, Contract.status.not_in(["PARSING", "ANALYZING"]))
        .values(
            status="PARSING",
            review_version=Contract.review_version + 1,
            risk_score=0,
            score_breakdown={},
            summary={},
            warnings=[],
            classification={},
            reviewed_at=None,
        )
    )
    if update_result.rowcount != 1:
        db.rollback()
        raise AppError("REVIEW_RUNNING", "这份合同已有审核任务", 409)
    db.flush()
    db.refresh(contract)
    model_info = (provider or LLMFactory.create()).get_model_info()
    task = ReviewTask(
        contract_id=contract.id,
        review_version=contract.review_version,
        provider=model_info["provider"],
        model=model_info["model"],
        prompt_version=VERSION,
        stage_description="等待本地审核执行器",
    )
    db.add(task)
    db.commit()
    return task, True


class TaskRunner:
    def submit(self, contract_id: int, task_id: int) -> None:
        raise NotImplementedError


class LocalTaskRunner(TaskRunner):
    """Single-process bounded worker concurrency; replace with Celery in a future deployment."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="review")

    def submit(self, contract_id: int, task_id: int) -> None:
        from app.services.pipeline import ReviewPipeline

        self.pool.submit(ReviewPipeline().run, contract_id, task_id)

    def close(self) -> None:
        self.pool.shutdown(wait=True)
