"""Role-aware business dashboard statistics."""

from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.dependencies import DB, CurrentUser
from app.models import Contract, ContractReview, RiskFinding
from app.models.entities import utcnow
from app.repositories.contracts import visible_contracts_filter

router = APIRouter(tags=["统计"])


@router.get("/dashboard/statistics")
def statistics(db: DB, user: CurrentUser, days: int = Query(7, ge=7, le=30)):
    query = select(Contract)
    visibility = visible_contracts_filter(user)
    if visibility is not None:
        query = query.where(visibility)
    contracts = list(db.scalars(query))
    contract_ids = [contract.id for contract in contracts]

    risk_query = select(RiskFinding.risk_level, RiskFinding.risk_name).join(
        Contract,
        (Contract.id == RiskFinding.contract_id) & (Contract.review_version == RiskFinding.review_version),
    )
    if visibility is not None:
        risk_query = risk_query.where(visibility)
    risks = list(db.execute(risk_query)) if contract_ids else []

    review_query = select(ContractReview).join(Contract, Contract.id == ContractReview.contract_id)
    if visibility is not None:
        review_query = review_query.where(visibility)
    reviews = list(db.scalars(review_query))
    submitted = [review for review in reviews if review.status == "SUBMITTED"]

    today = utcnow().date()
    completed = [contract for contract in contracts if contract.status == "COMPLETED"]
    trend = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        trend.append(
            {
                "date": str(day),
                "count": sum(bool(c.reviewed_at and c.reviewed_at.date() == day) for c in completed),
                "created": sum(bool(c.created_at and c.created_at.date() == day) for c in contracts),
            }
        )

    workflows = Counter(contract.workflow_status for contract in contracts)
    return {
        "role": user.role,
        "total_contracts": len(contracts),
        "completed": len(completed),
        "in_progress": sum(c.status in {"PARSING", "ANALYZING", "PARSED"} for c in contracts),
        "high_risk_contracts": sum(c.risk_score > 60 for c in completed),
        "today_reviews": sum(bool(c.reviewed_at and c.reviewed_at.date() == today) for c in completed),
        "month_reviews": sum(
            bool(c.reviewed_at and c.reviewed_at.year == today.year and c.reviewed_at.month == today.month)
            for c in completed
        ),
        "average_risk_score": round(sum(c.risk_score for c in completed) / max(1, len(completed)), 1),
        "total_risks": len(risks),
        "contract_types": dict(Counter(c.contract_type for c in contracts)),
        "risk_levels": dict(Counter(row[0] for row in risks)),
        "top_risks": dict(Counter(row[1] for row in risks).most_common(10)),
        "workflow": dict(workflows),
        "pending_legal": sum(
            c.workflow_status == "PENDING_LEGAL" and c.claimed_by_id is None for c in contracts
        ),
        "waiting_business": sum(c.workflow_status == "WAITING_BUSINESS" for c in contracts),
        "pending_rereview": sum(
            c.workflow_status == "PENDING_REREVIEW" for c in contracts
        ),
        "in_legal_review": sum(c.workflow_status == "IN_LEGAL_REVIEW" for c in contracts),
        "passed": workflows.get("PASSED", 0),
        "rejected": workflows.get("REJECTED", 0),
        "today_uploaded": sum(bool(c.created_at and c.created_at.date() == today) for c in contracts),
        "today_reviewed": sum(
            bool(review.submitted_at and review.submitted_at.date() == today) for review in submitted
        ),
        "my_reviews": sum(review.reviewer_id == user.id for review in submitted),
        "my_reviewing": sum(
            c.claimed_by_id == user.id
            and c.workflow_status in ("IN_LEGAL_REVIEW", "PENDING_REREVIEW")
            for c in contracts
        ),
        "trend": trend,
    }
