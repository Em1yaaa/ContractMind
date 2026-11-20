"""Risk treatment suggestion library and reviewer decision workflow.

The library stores enterprise policy.  During the AI pre-review each identified
risk is matched against the library (risk type + contract type + our party
role), the matches are handed to the model together with the contract clause and
related standard clauses, and the context-adjusted text is stored per risk.

AI never changes the contract, the review conclusion or the workflow state: a
reviewer must adopt / edit / reject and publish the suggestions explicitly.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.workflow import ROLE_ADMIN, ROLE_REVIEWER
from app.llm.service import LLMService
from app.models import (
    ClauseComparison,
    Contract,
    ContractRiskSuggestion,
    RiskFinding,
    RiskSuggestion,
    StandardClause,
    User,
)
from app.models.entities import utcnow
from app.risk_engine.taxonomy import canonical_risk_type
from app.schemas.suggestions import SuggestionBatch
from app.services.timezone import project_isoformat

ACTION_LABELS = {
    "REPLACE": "替换条款",
    "DELETE": "删除表述",
    "ADD": "补充条款",
    "LIMIT": "增加限制",
    "CLARIFY": "澄清表述",
    "NEGOTIATE": "协商调整",
}
PARTY_ROLE_LABELS = {
    "ANY": "任意身份",
    "BUYER": "我方为采购方",
    "SUPPLIER": "我方为供应方",
    "LESSOR": "我方为出租方",
    "LESSEE": "我方为承租方",
    "EMPLOYER": "我方为用人单位",
    "EMPLOYEE": "我方为劳动者",
}
STATUS_LABELS = {
    "PROPOSED": "待确认",
    "ADOPTED": "已采纳",
    "EDITED": "已编辑",
    "ALTERNATIVE": "采用备选方案",
    "REJECTED": "已拒绝",
    "PUBLISHED": "已发布",
}
SOURCE_LABELS = {
    "ENTERPRISE": "企业建议",
    "AI_ONLY": "AI 生成建议，未经企业规则确认",
}
LEVEL_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
MAX_RISKS = 12
BATCH_SIZE = 4
MAX_BATCHES = 3


def iso(value):
    return project_isoformat(value) if value else None


def party_role_of(contract: Contract) -> str:
    return (contract.our_party_role or "ANY").upper()


def matches_contract_type(row: RiskSuggestion, contract_type: str) -> bool:
    types = [str(item).upper() for item in (row.applicable_contract_types or [])]
    return not types or contract_type.upper() in types


def matches_party(row: RiskSuggestion, contract: Contract) -> bool:
    role = (row.party_role or "ANY").upper()
    return role == "ANY" or role == party_role_of(contract)


def library_matches(
    db: Session, contract: Contract, risk_type: str
) -> list[RiskSuggestion]:
    """Enabled library rows applicable to this risk, contract type and party role."""
    canonical = canonical_risk_type(risk_type)
    rows = db.scalars(select(RiskSuggestion).where(RiskSuggestion.enabled.is_(True)))
    matched: list[RiskSuggestion] = []
    for row in rows:
        if canonical_risk_type(row.risk_type) != canonical:
            continue
        if not matches_contract_type(row, contract.contract_type):
            continue
        if not matches_party(row, contract):
            continue
        matched.append(row)
    # mandatory first, then explicit priority, then role-specific before ANY
    matched.sort(
        key=lambda row: (
            0 if row.is_mandatory else 1,
            -int(row.priority or 0),
            0 if (row.party_role or "ANY").upper() != "ANY" else 1,
            row.id,
        )
    )
    return matched


def standard_texts_for(db: Session, contract: Contract, rows: list[RiskSuggestion]) -> list[dict]:
    ids = {row.standard_clause_id for row in rows if row.standard_clause_id}
    if not ids:
        return []
    standards = db.scalars(
        select(StandardClause).where(StandardClause.id.in_(ids), StandardClause.enabled.is_(True))
    )
    return [
        {"id": row.id, "name": row.name, "text": row.standard_text}
        for row in standards
    ]


def _comparison_standards(db: Session, contract_id: int, version: int, clause_number: str) -> list[dict]:
    rows = db.scalars(
        select(ClauseComparison).where(
            ClauseComparison.contract_id == contract_id,
            ClauseComparison.review_version == version,
            ClauseComparison.clause_number == clause_number,
        )
    )
    return [
        {"id": row.standard_clause_id, "name": row.standard_name, "text": row.standard_clause}
        for row in rows
        if row.standard_name
    ][:2]


def review_risks(db: Session, contract_id: int, version: int) -> list[RiskFinding]:
    risks = list(
        db.scalars(
            select(RiskFinding).where(
                RiskFinding.contract_id == contract_id,
                RiskFinding.review_version == version,
            )
        )
    )
    risks.sort(key=lambda risk: (LEVEL_ORDER.get(risk.risk_level, 3), -risk.confidence))
    return risks[:MAX_RISKS]


def _fallback_text(row: RiskSuggestion | None) -> str:
    if row:
        return row.template_text
    return ""


def generate_suggestions(
    db: Session,
    contract: Contract,
    version: int,
    llm: LLMService,
) -> dict:
    """Match library suggestions, ask the model to adapt them, persist per risk.

    Returns a summary dict used by the pipeline stage result.
    """
    risks = review_risks(db, contract.id, version)
    if not risks:
        return {"created": 0, "matched": 0, "ai_only": 0, "batches": 0, "warnings": []}

    payload_rows: list[dict] = []
    plan: dict[tuple[str, str], dict] = {}
    matched_count = 0
    for risk in risks:
        risk_type = canonical_risk_type(risk.risk_type, risk.risk_name)
        rows = library_matches(db, contract, risk_type)
        standards = standard_texts_for(db, contract, rows) + _comparison_standards(
            db, contract.id, version, risk.clause_number
        )
        enterprise = [
            {
                "id": row.id,
                "name": row.name,
                "description": row.description,
                "recommended_action": row.recommended_action,
                "template_text": row.template_text,
                "alternatives": row.alternatives or [],
                "is_mandatory": row.is_mandatory,
                "priority": row.priority,
            }
            for row in rows[:3]
        ]
        if rows:
            matched_count += 1
        key = (risk_type, risk.clause_number)
        plan[key] = {
            "risk": risk,
            "rows": rows,
            "enterprise": enterprise,
            "standards": standards,
        }
        payload_rows.append(
            {
                "risk_type": risk_type,
                "risk_name": risk.risk_name,
                "risk_level": risk.risk_level,
                "clause_number": risk.clause_number,
                "evidence": risk.evidence,
                "original_clause": risk.original_clause,
                "enterprise_suggestions": enterprise,
                "standard_clauses": standards,
            }
        )

    base_payload = {
        "contract_type": contract.contract_type,
        "our_party_role": party_role_of(contract),
        "party_role_label": PARTY_ROLE_LABELS.get(party_role_of(contract), party_role_of(contract)),
        "risks": [],
    }

    results: dict[tuple[str, str], dict] = {}
    warnings: list[str] = []
    batches = 0
    for start in range(0, len(payload_rows), BATCH_SIZE):
        if batches >= MAX_BATCHES:
            break
        batch = payload_rows[start : start + BATCH_SIZE]
        batches += 1
        try:
            output = llm.call(
                "risk_suggestion",
                {**base_payload, "risks": batch},
                SuggestionBatch,
            )
        except AppError as exc:
            warnings.append(
                f"AI 修改建议生成失败（第 {batches} 批，{exc.code}），已保留企业预设建议供人工确认"
            )
            continue
        for item in output.suggestions:
            results[(canonical_risk_type(item.risk_type), item.clause_number)] = item.model_dump()

    created = 0
    ai_only = 0
    for key, entry in plan.items():
        risk = entry["risk"]
        rows = entry["rows"]
        model_row = results.get(key) or results.get((key[0], "")) or {}
        ai_text = (model_row.get("suggestion_text") or "").strip()
        if not ai_text:
            ai_text = _fallback_text(rows[0] if rows else None)
        source = "ENTERPRISE" if rows else "AI_ONLY"
        if source == "AI_ONLY":
            ai_only += 1
        alternatives: list[dict] = []
        for row in rows[:3]:
            for alt in (row.alternatives or [])[:3]:
                if isinstance(alt, dict) and alt.get("text"):
                    alternatives.append(
                        {
                            "label": str(alt.get("label") or row.name)[:120],
                            "text": str(alt["text"])[:4000],
                            "library_id": row.id,
                        }
                    )
        standards = entry["standards"]
        db.add(
            ContractRiskSuggestion(
                contract_id=contract.id,
                review_version=version,
                risk_finding_id=risk.id,
                risk_type=key[0],
                risk_name=risk.risk_name,
                risk_level=risk.risk_level,
                clause_number=risk.clause_number,
                library_id=rows[0].id if rows else None,
                matched_library_ids=[row.id for row in rows],
                enterprise_text="\n\n".join(
                    f"{row.name}：{row.description}\n{row.template_text}" for row in rows[:3]
                ),
                standard_clause_id=standards[0]["id"] if standards else None,
                standard_text="\n\n".join(item["text"] for item in standards[:2]),
                ai_text=ai_text,
                final_text="",
                alternatives=alternatives[:6],
                source=source,
                status="PROPOSED",
                generated_by=f"{llm.last_provider}:{llm.last_model}",
            )
        )
        created += 1
    db.commit()
    return {
        "created": created,
        "matched": matched_count,
        "ai_only": ai_only,
        "batches": batches,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------
# Reviewer decisions
# --------------------------------------------------------------------------
def _owned_suggestion(db: Session, contract_id: int, suggestion_id: int) -> ContractRiskSuggestion:
    row = db.get(ContractRiskSuggestion, suggestion_id)
    if not row or row.contract_id != contract_id:
        raise AppError("NOT_FOUND", "修改建议不存在", 404)
    return row


def _require_reviewer(user: User) -> None:
    if user.role not in (ROLE_REVIEWER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有法务审核员可以处理修改建议", 403)


def _set_decision(
    row: ContractRiskSuggestion,
    user: User,
    *,
    status: str,
    final_text: str,
    note: str = "",
) -> None:
    row.status = status
    row.final_text = final_text
    row.reviewer_id = user.id
    row.reviewer_note = note
    row.reject_reason = ""


def adopt_suggestion(
    db: Session,
    contract_id: int,
    suggestion_id: int,
    user: User,
    *,
    final_text: str | None = None,
    alternative_index: int | None = None,
    note: str = "",
) -> ContractRiskSuggestion:
    _require_reviewer(user)
    row = _owned_suggestion(db, contract_id, suggestion_id)
    if row.status == "PUBLISHED":
        raise AppError("SUGGESTION_PUBLISHED", "已发布的修改意见不能直接修改，请重新发起审核", 409)
    alternatives = row.alternatives or []
    if alternative_index is not None:
        if alternative_index >= len(alternatives):
            raise AppError("INVALID_ALTERNATIVE", "备选方案不存在", 422)
        text = str(alternatives[alternative_index].get("text") or "").strip()
        if not text:
            raise AppError("INVALID_ALTERNATIVE", "备选方案缺少文本", 422)
        _set_decision(row, user, status="ALTERNATIVE", final_text=text, note=note)
    else:
        text = (final_text or "").strip() or row.ai_text or row.enterprise_text
        if not text:
            raise AppError("INVALID_SUGGESTION", "请先填写修改建议文本", 422)
        _set_decision(row, user, status="ADOPTED", final_text=text, note=note)
    db.commit()
    return row


def edit_suggestion(
    db: Session,
    contract_id: int,
    suggestion_id: int,
    user: User,
    *,
    final_text: str,
    note: str = "",
) -> ContractRiskSuggestion:
    _require_reviewer(user)
    row = _owned_suggestion(db, contract_id, suggestion_id)
    if row.status == "PUBLISHED":
        raise AppError("SUGGESTION_PUBLISHED", "已发布的修改意见不能直接修改，请重新发起审核", 409)
    if not final_text.strip():
        raise AppError("INVALID_SUGGESTION", "修改建议不能为空", 422)
    _set_decision(row, user, status="EDITED", final_text=final_text.strip(), note=note)
    db.commit()
    return row


def reject_suggestion(
    db: Session,
    contract_id: int,
    suggestion_id: int,
    user: User,
    *,
    reason: str,
) -> ContractRiskSuggestion:
    _require_reviewer(user)
    row = _owned_suggestion(db, contract_id, suggestion_id)
    if row.status == "PUBLISHED":
        raise AppError("SUGGESTION_PUBLISHED", "已发布的修改意见不能直接撤回", 409)
    row.status = "REJECTED"
    row.reject_reason = reason.strip()
    row.reviewer_id = user.id
    row.final_text = ""
    db.commit()
    return row


def publish_suggestions(
    db: Session, contract: Contract, user: User, *, review_version: int | None = None
) -> int:
    """Publish the reviewer's confirmed suggestions so the requester can read them."""
    _require_reviewer(user)
    version = review_version if review_version is not None else contract.review_version
    rows = db.scalars(
        select(ContractRiskSuggestion).where(
            ContractRiskSuggestion.contract_id == contract.id,
            ContractRiskSuggestion.review_version == version,
            ContractRiskSuggestion.status.in_(("ADOPTED", "EDITED", "ALTERNATIVE")),
        )
    )
    published = 0
    for row in rows:
        row.status = "PUBLISHED"
        row.published_at = utcnow()
        row.reviewer_id = row.reviewer_id or user.id
        published += 1
    db.commit()
    return published


# --------------------------------------------------------------------------
# Serialization
# --------------------------------------------------------------------------
def serialize_suggestion(db: Session, row: ContractRiskSuggestion, viewer: User) -> dict:
    staff = viewer.role in (ROLE_REVIEWER, ROLE_ADMIN)
    names = {}
    if row.reviewer_id:
        reviewer = db.get(User, row.reviewer_id)
        names = {row.reviewer_id: reviewer.display_name if reviewer else ""}
    payload = {
        "id": row.id,
        "contract_id": row.contract_id,
        "review_version": row.review_version,
        "risk_finding_id": row.risk_finding_id,
        "risk_type": row.risk_type,
        "risk_name": row.risk_name,
        "risk_level": row.risk_level,
        "clause_number": row.clause_number,
        "source": row.source,
        "source_label": SOURCE_LABELS.get(row.source, row.source),
        "status": row.status,
        "status_label": STATUS_LABELS.get(row.status, row.status),
        "final_text": row.final_text,
        "alternatives": row.alternatives if staff else [],
        "published_at": iso(row.published_at),
        "reviewer_id": row.reviewer_id,
        "reviewer_name": names.get(row.reviewer_id or 0, ""),
    }
    if staff:
        payload.update(
            {
                "library_id": row.library_id,
                "matched_library_ids": row.matched_library_ids or [],
                "enterprise_text": row.enterprise_text,
                "standard_clause_id": row.standard_clause_id,
                "standard_text": row.standard_text,
                "ai_text": row.ai_text,
                "reviewer_note": row.reviewer_note,
                "reject_reason": row.reject_reason,
                "generated_by": row.generated_by,
            }
        )
    return payload


def list_contract_suggestions(db: Session, contract: Contract, viewer: User) -> list[dict]:
    rows = db.scalars(
        select(ContractRiskSuggestion)
        .where(
            ContractRiskSuggestion.contract_id == contract.id,
            ContractRiskSuggestion.review_version == contract.review_version,
        )
        .order_by(ContractRiskSuggestion.id)
    )
    staff = viewer.role in (ROLE_REVIEWER, ROLE_ADMIN)
    payload = []
    for row in rows:
        if not staff and row.status != "PUBLISHED":
            continue
        payload.append(serialize_suggestion(db, row, viewer))
    return payload


def published_count(db: Session, contract_id: int, version: int) -> int:
    return int(
        db.scalar(
            select(func.count(ContractRiskSuggestion.id)).where(
                ContractRiskSuggestion.contract_id == contract_id,
                ContractRiskSuggestion.review_version == version,
                ContractRiskSuggestion.status == "PUBLISHED",
            )
        )
        or 0
    )
