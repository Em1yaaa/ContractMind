from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.dependencies import DB, CurrentUser
from app.models import Contract, RiskFinding
from app.models.entities import utcnow

router = APIRouter(tags=["统计"])


@router.get("/dashboard/statistics")
def statistics(db: DB, user: CurrentUser, days: int = Query(7, ge=7, le=30)):
    query = select(Contract)
    if user.role != "ADMIN":
        query = query.where(Contract.owner_id == user.id)
    contracts = list(db.scalars(query))
    risk_query = select(RiskFinding.risk_level, RiskFinding.risk_name).join(
        Contract,
        (Contract.id == RiskFinding.contract_id) & (Contract.review_version == RiskFinding.review_version),
    )
    if user.role != "ADMIN":
        risk_query = risk_query.where(Contract.owner_id == user.id)
    risks = list(db.execute(risk_query))
    today = utcnow().date()
    completed = [contract for contract in contracts if contract.status == "COMPLETED"]
    trend = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        trend.append(
            {
                "date": str(day),
                "count": sum(bool(c.reviewed_at and c.reviewed_at.date() == day) for c in completed),
            }
        )
    return {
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
        "trend": trend,
    }
