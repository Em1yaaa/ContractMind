from datetime import datetime

from sqlalchemy import select
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.workflow import ROLE_ADMIN, ROLE_BUSINESS, ROLE_REVIEWER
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
from app.risk_engine.evidence import trim_risk_context
from app.risk_engine.taxonomy import canonical_risk_name, canonical_risk_type
from app.services.missing import canonical_missing_code, missing_type_for_result
from app.services.timezone import project_isoformat

RESULT_MODELS = {
    "pages": ContractPage,
    "clauses": ContractClause,
    "elements": ContractElement,
    "risks": RiskFinding,
    "visual_findings": VisualFinding,
    "clause_comparisons": ClauseComparison,
    "missing_clauses": MissingClause,
}

def visible_contracts_filter(user: User):
    """SQL condition restricting contract rows to those the role may read."""
    if user.role == ROLE_ADMIN:
        return None
    if user.role == ROLE_BUSINESS:
        return Contract.owner_id == user.id
    if user.role == ROLE_REVIEWER:
        return None
    return Contract.id < 0  # unknown role: deny everything


def can_view_contract(db: Session, contract: Contract, user: User | None) -> bool:
    if user is None:
        return True
    if user.role in (ROLE_ADMIN, ROLE_REVIEWER):
        return True
    if user.role == ROLE_BUSINESS:
        return contract.owner_id == user.id
    return False


def serialize(entity, *, exclude: set[str] | None = None) -> dict:
    result = {
        attr.key: getattr(entity, attr.key)
        for attr in inspect(entity).mapper.column_attrs
        if attr.key not in (exclude or set())
    }
    result = {
        key: project_isoformat(value) if isinstance(value, datetime) else value
        for key, value in result.items()
    }
    if isinstance(entity, RiskFinding):
        result["risk_type"] = canonical_risk_type(entity.risk_type, entity.risk_name)
        result["risk_name"] = canonical_risk_name(entity.risk_type, entity.risk_name)
        result["original_clause"] = trim_risk_context(entity.original_clause, entity.evidence)
    elif isinstance(entity, MissingClause):
        result["missing_type"] = missing_type_for_result(entity.name, entity.reason)
        result["missing_code"] = canonical_missing_code(entity.name)
    return result


def get_contract(
    db: Session,
    contract_id: int,
    user: User | None = None,
    *,
    allow_roles: tuple[str, ...] | None = None,
    action: str = "view",
) -> Contract:
    contract = db.get(Contract, contract_id)
    if not contract or not can_view_contract(db, contract, user):
        raise AppError("CONTRACT_NOT_FOUND", "合同不存在或无权访问", 404)
    if allow_roles is not None and user is not None and user.role not in allow_roles:
        raise AppError("FORBIDDEN", "当前角色无权执行此操作", 403)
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
