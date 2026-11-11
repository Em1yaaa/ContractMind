import json

from fastapi import APIRouter, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from sqlalchemy import select

from app.api.dependencies import DB, AdminUser, CurrentUser
from app.core.errors import AppError
from app.models import Contract, Feedback, LLMCallLog, RiskFinding, RiskRule, StandardClause
from app.repositories.contracts import get_contract, serialize, visible_contracts_filter
from app.schemas.domain import FeedbackInput, RuleInput, StandardInput

router = APIRouter(tags=["企业规则与反馈"])


def update_entity(db, model, entity_id: int, body):
    entity = db.get(model, entity_id)
    if not entity:
        raise AppError("NOT_FOUND", "记录不存在", 404)
    for key, value in body.model_dump().items():
        setattr(entity, key, value)
    db.commit()
    return serialize(entity)


def delete_entity(db, model, entity_id: int):
    entity = db.get(model, entity_id)
    if not entity:
        raise AppError("NOT_FOUND", "记录不存在", 404)
    db.delete(entity)
    db.commit()
    return {"ok": True}


@router.get("/risk-rules")
def risk_rules(
    db: DB,
    user: CurrentUser,
    q: str = Query("", max_length=100),
    category: str | None = None,
    enabled: bool | None = None,
):
    query = select(RiskRule)
    if q:
        query = query.where(
            RiskRule.name.contains(q, autoescape=True) | RiskRule.code.contains(q, autoescape=True)
        )
    if category:
        query = query.where(RiskRule.category == category)
    if enabled is not None:
        query = query.where(RiskRule.enabled == enabled)
    return [serialize(row) for row in db.scalars(query.order_by(RiskRule.id).limit(1000))]


@router.post("/risk-rules", status_code=201)
def create_rule(body: RuleInput, db: DB, user: AdminUser):
    row = RiskRule(**body.model_dump())
    db.add(row)
    db.commit()
    return serialize(row)


@router.put("/risk-rules/{entity_id}")
def change_rule(entity_id: int, body: RuleInput, db: DB, user: AdminUser):
    return update_entity(db, RiskRule, entity_id, body)


@router.delete("/risk-rules/{entity_id}")
def remove_rule(entity_id: int, db: DB, user: AdminUser):
    return delete_entity(db, RiskRule, entity_id)


@router.get("/standard-clauses")
def standard_clauses(
    db: DB,
    user: CurrentUser,
    q: str = Query("", max_length=100),
    contract_type: str | None = None,
    category: str | None = None,
    enabled: bool | None = None,
):
    query = select(StandardClause)
    if q:
        query = query.where(
            StandardClause.name.contains(q, autoescape=True)
            | StandardClause.standard_text.contains(q, autoescape=True)
        )
    if contract_type:
        query = query.where(StandardClause.contract_type.in_(["ALL", contract_type]))
    if category:
        query = query.where(StandardClause.clause_category == category)
    if enabled is not None:
        query = query.where(StandardClause.enabled == enabled)
    return [serialize(row) for row in db.scalars(query.order_by(StandardClause.id).limit(1000))]


@router.post("/standard-clauses", status_code=201)
def create_standard(body: StandardInput, db: DB, user: AdminUser):
    row = StandardClause(**body.model_dump())
    db.add(row)
    db.commit()
    return serialize(row)


@router.put("/standard-clauses/{entity_id}")
def change_standard(entity_id: int, body: StandardInput, db: DB, user: AdminUser):
    return update_entity(db, StandardClause, entity_id, body)


@router.delete("/standard-clauses/{entity_id}")
def remove_standard(entity_id: int, db: DB, user: AdminUser):
    return delete_entity(db, StandardClause, entity_id)


@router.get("/risks/{risk_id}")
def risk_detail(risk_id: int, db: DB, user: CurrentUser):
    risk = db.get(RiskFinding, risk_id)
    if not risk:
        raise AppError("NOT_FOUND", "风险不存在", 404)
    get_contract(db, risk.contract_id, user)
    return serialize(risk)


@router.post("/risks/{risk_id}/feedback")
def save_feedback(risk_id: int, body: FeedbackInput, db: DB, user: CurrentUser):
    risk = db.get(RiskFinding, risk_id)
    if not risk:
        raise AppError("NOT_FOUND", "风险不存在", 404)
    get_contract(db, risk.contract_id, user)
    feedback = db.scalar(select(Feedback).where(Feedback.risk_id == risk_id, Feedback.user_id == user.id))
    if feedback is None:
        feedback = Feedback(
            contract_id=risk.contract_id, risk_id=risk_id, user_id=user.id, **body.model_dump()
        )
        db.add(feedback)
    else:
        for key, value in body.model_dump().items():
            setattr(feedback, key, value)
    db.commit()
    return serialize(feedback)


def feedback_data(db, user) -> list[dict]:
    query = (
        select(Feedback, RiskFinding, Contract.name)
        .join(RiskFinding, RiskFinding.id == Feedback.risk_id)
        .join(Contract, Contract.id == Feedback.contract_id)
    )
    if user.role != "ADMIN":
        visibility = visible_contracts_filter(user)
        if visibility is not None:
            query = query.where(visibility)
    return [
        {**serialize(f), "contract_name": name, "risk": serialize(r)}
        for f, r, name in db.execute(query.order_by(Feedback.updated_at.desc()))
    ]


@router.get("/feedback")
def feedback_list(db: DB, user: CurrentUser):
    return feedback_data(db, user)


@router.get("/feedback/export/{format}")
def export_feedback(format: str, db: DB, user: AdminUser):
    if format not in {"json", "jsonl"}:
        raise AppError("INVALID_FORMAT", "只支持 JSON / JSONL")
    rows = feedback_data(db, user)
    call_ids = {row["risk"]["llm_call_id"] for row in rows if row["risk"]["llm_call_id"]}
    logs = (
        {log.id: serialize(log) for log in db.scalars(select(LLMCallLog).where(LLMCallLog.id.in_(call_ids)))}
        if call_ids
        else {}
    )
    for row in rows:
        row["llm_call"] = logs.get(row["risk"]["llm_call_id"])
        row["schema_version"] = "feedback-v1"
    rows = jsonable_encoder(rows)
    content = (
        json.dumps(rows, ensure_ascii=False, indent=2)
        if format == "json"
        else "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    )
    return Response(
        content,
        media_type="application/json" if format == "json" else "application/x-ndjson",
        headers={
            "Content-Disposition": f'attachment; filename="feedback.{format}"',
            "Cache-Control": "no-store",
        },
    )
