from sqlalchemy import select
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    ClauseComparison,
    Contract,
    ContractClause,
    ContractElement,
    ContractPage,
    MissingClause,
    ReviewTask,
    RiskFinding,
    User,
    VisualFinding,
)

RESULT_MODELS = {
    "pages": ContractPage,
    "clauses": ContractClause,
    "elements": ContractElement,
    "risks": RiskFinding,
    "visual_findings": VisualFinding,
    "clause_comparisons": ClauseComparison,
    "missing_clauses": MissingClause,
}


def serialize(entity, *, exclude: set[str] | None = None) -> dict:
    return {
        attr.key: getattr(entity, attr.key)
        for attr in inspect(entity).mapper.column_attrs
        if attr.key not in (exclude or set())
    }


def get_contract(db: Session, contract_id: int, user: User | None = None) -> Contract:
    contract = db.get(Contract, contract_id)
    if not contract or (user and user.role != "ADMIN" and contract.owner_id != user.id):
        raise AppError("CONTRACT_NOT_FOUND", "合同不存在或无权访问", 404)
    return contract


def version_rows(db: Session, model, contract: Contract, version: int | None = None) -> list:
    return list(
        db.scalars(
            select(model)
            .where(
                model.contract_id == contract.id,
                model.review_version == (version if version is not None else contract.review_version),
            )
            .order_by(model.id)
        )
    )


def contract_result(db: Session, contract: Contract, version: int | None = None) -> dict:
    result = serialize(contract, exclude={"stored_filename", "normalized_text"})
    result.update(
        {
            key: [serialize(row) for row in version_rows(db, model, contract, version)]
            for key, model in RESULT_MODELS.items()
        }
    )
    task = db.scalar(
        select(ReviewTask)
        .where(
            ReviewTask.contract_id == contract.id,
            ReviewTask.review_version == (version if version is not None else contract.review_version),
        )
        .order_by(ReviewTask.id.desc())
    )
    result["task"] = serialize(task) if task else None
    if version is not None and version != contract.review_version:
        if not task:
            raise AppError("CONTRACT_NOT_FOUND", "审核版本不存在", 404)
        result.update(task.result_snapshot)
        result["review_version"] = version
    return result
