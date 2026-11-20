from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.dependencies import DB, AdminUser, CurrentUser, ModelSettings, ReviewerUser
from app.core.errors import AppError
from app.core.workflow import ROLE_ADMIN, ROLE_REVIEWER
from app.llm.factory import LLMFactory
from app.models import RiskSuggestion, StandardClause
from app.repositories.contracts import get_contract, serialize
from app.risk_engine.taxonomy import CANONICAL_RISK_NAMES
from app.schemas.suggestions import (
    RiskSuggestionInput,
    SuggestionAdopt,
    SuggestionEdit,
    SuggestionReject,
)
from app.services.audit import record_audit
from app.services.suggestions import (
    ACTION_LABELS,
    PARTY_ROLE_LABELS,
    adopt_suggestion,
    edit_suggestion,
    generate_suggestions,
    list_contract_suggestions,
    publish_suggestions,
    reject_suggestion,
    serialize_suggestion,
)

router = APIRouter(tags=["风险处理建议"])


def library_staff(user: CurrentUser) -> None:
    if user.role not in (ROLE_REVIEWER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "当前角色不能查看企业风险处理建议库", 403)


def suggestion_payload(db, row: RiskSuggestion) -> dict:
    payload = serialize(row)
    standard = db.get(StandardClause, row.standard_clause_id) if row.standard_clause_id else None
    payload["standard_clause_name"] = standard.name if standard else ""
    payload["standard_clause_text"] = standard.standard_text if standard else ""
    return payload


@router.get("/risk-suggestions/options")
def options(db: DB, user: CurrentUser):
    library_staff(user)
    standards = db.scalars(
        select(StandardClause).where(StandardClause.enabled.is_(True)).order_by(StandardClause.name)
    )
    return {
        "risk_types": [
            {"code": code, "name": name} for code, name in CANONICAL_RISK_NAMES.items()
        ],
        "contract_types": [
            "PURCHASE",
            "SALES",
            "NDA",
            "OUTSOURCING",
            "EMPLOYMENT",
            "LEASE",
            "TECH_SERVICE",
            "SOFTWARE",
            "COOPERATION",
            "LOAN",
            "OTHER",
        ],
        "party_roles": [{"code": code, "label": label} for code, label in PARTY_ROLE_LABELS.items()],
        "actions": [{"code": code, "label": label} for code, label in ACTION_LABELS.items()],
        "standard_clauses": [
            {"id": row.id, "code": row.code, "name": row.name} for row in standards
        ],
    }


@router.get("/risk-suggestions")
def list_library(
    db: DB,
    user: CurrentUser,
    q: str = Query("", max_length=100),
    risk_type: str | None = None,
    contract_type: str | None = None,
    enabled: bool | None = None,
):
    library_staff(user)
    filters = []
    if q:
        filters.append(RiskSuggestion.name.contains(q, autoescape=True))
    if risk_type:
        filters.append(RiskSuggestion.risk_type == risk_type)
    if enabled is not None:
        filters.append(RiskSuggestion.enabled.is_(enabled))
    rows = list(
        db.scalars(
            select(RiskSuggestion)
            .where(*filters)
            .order_by(RiskSuggestion.risk_type, RiskSuggestion.priority.desc(), RiskSuggestion.id)
        )
    )
    if contract_type:
        rows = [
            row
            for row in rows
            if not row.applicable_contract_types
            or contract_type.upper() in [str(item).upper() for item in row.applicable_contract_types]
        ]
    return [suggestion_payload(db, row) for row in rows]


@router.post("/risk-suggestions", status_code=201)
def create_suggestion(body: RiskSuggestionInput, db: DB, user: AdminUser):
    row = RiskSuggestion(**body.model_dump())
    db.add(row)
    record_audit(
        db,
        user,
        "SUGGESTION_LIBRARY_CREATE",
        target_type="risk_suggestion",
        target_id=None,
        detail={"name": body.name, "risk_type": body.risk_type},
    )
    db.commit()
    return suggestion_payload(db, row)


@router.put("/risk-suggestions/{suggestion_id}")
def update_suggestion(
    suggestion_id: int, body: RiskSuggestionInput, db: DB, user: AdminUser
):
    row = db.get(RiskSuggestion, suggestion_id)
    if not row:
        raise AppError("NOT_FOUND", "建议不存在", 404)
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    record_audit(
        db,
        user,
        "SUGGESTION_LIBRARY_UPDATE",
        target_type="risk_suggestion",
        target_id=row.id,
        detail={"name": row.name},
    )
    db.commit()
    return suggestion_payload(db, row)


@router.delete("/risk-suggestions/{suggestion_id}")
def delete_suggestion(suggestion_id: int, db: DB, user: AdminUser):
    row = db.get(RiskSuggestion, suggestion_id)
    if not row:
        raise AppError("NOT_FOUND", "建议不存在", 404)
    db.delete(row)
    record_audit(
        db,
        user,
        "SUGGESTION_LIBRARY_DELETE",
        target_type="risk_suggestion",
        target_id=suggestion_id,
        detail={"name": row.name},
    )
    db.commit()
    return {"ok": True}


@router.get("/contracts/{contract_id}/risk-suggestions")
def contract_suggestions(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    return list_contract_suggestions(db, contract, user)


@router.post("/contracts/{contract_id}/risk-suggestions/generate")
def regenerate(
    contract_id: int,
    db: DB,
    user: ReviewerUser,
    config: ModelSettings,
):
    """Re-run suggestion matching for the current version (reviewer maintenance)."""
    from app.llm.service import LLMService

    contract = get_contract(db, contract_id, user)
    llm = LLMService(db, contract_id=contract.id, provider=LLMFactory.create(config))
    summary = generate_suggestions(db, contract, contract.review_version, llm)
    record_audit(
        db,
        user,
        "SUGGESTION_GENERATE",
        target_type="contract",
        target_id=contract.id,
        detail={"created": summary["created"], "matched": summary["matched"]},
    )
    db.commit()
    return summary


@router.post("/contracts/{contract_id}/risk-suggestions/{suggestion_id}/adopt")
def adopt(
    contract_id: int,
    suggestion_id: int,
    body: SuggestionAdopt,
    db: DB,
    user: ReviewerUser,
):
    row = adopt_suggestion(
        db,
        contract_id,
        suggestion_id,
        user,
        final_text=body.final_text,
        alternative_index=body.alternative_index,
        note=body.note,
    )
    record_audit(
        db,
        user,
        "SUGGESTION_ADOPT",
        target_type="contract",
        target_id=contract_id,
        detail={"suggestion_id": row.id, "status": row.status},
    )
    db.commit()
    return serialize_suggestion(db, row, user)


@router.post("/contracts/{contract_id}/risk-suggestions/{suggestion_id}/edit")
def edit(
    contract_id: int,
    suggestion_id: int,
    body: SuggestionEdit,
    db: DB,
    user: ReviewerUser,
):
    row = edit_suggestion(
        db, contract_id, suggestion_id, user, final_text=body.final_text, note=body.note
    )
    record_audit(
        db,
        user,
        "SUGGESTION_EDIT",
        target_type="contract",
        target_id=contract_id,
        detail={"suggestion_id": row.id},
    )
    db.commit()
    return serialize_suggestion(db, row, user)


@router.post("/contracts/{contract_id}/risk-suggestions/{suggestion_id}/reject")
def reject(
    contract_id: int,
    suggestion_id: int,
    body: SuggestionReject,
    db: DB,
    user: ReviewerUser,
):
    row = reject_suggestion(db, contract_id, suggestion_id, user, reason=body.reason)
    record_audit(
        db,
        user,
        "SUGGESTION_REJECT",
        target_type="contract",
        target_id=contract_id,
        detail={"suggestion_id": row.id},
    )
    db.commit()
    return serialize_suggestion(db, row, user)


@router.post("/contracts/{contract_id}/risk-suggestions/publish")
def publish(contract_id: int, db: DB, user: ReviewerUser):
    contract = get_contract(db, contract_id, user)
    published = publish_suggestions(db, contract, user)
    record_audit(
        db,
        user,
        "SUGGESTION_PUBLISH",
        target_type="contract",
        target_id=contract.id,
        detail={"published": published, "version": contract.review_version},
    )
    db.commit()
    return {"ok": True, "published": published, "version": contract.review_version}

