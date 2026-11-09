import re

from app.risk_engine.taxonomy import canonical_risk_type, is_aggregate_risk
from app.services.missing import missing_type_for_result


class RiskScoreService:
    WEIGHTS = {"HIGH": 15, "MEDIUM": 8, "LOW": 3}
    MISSING_WEIGHTS = {"HIGH": 7, "MEDIUM": 4, "LOW": 2}
    CLAUSE_CAP = 20
    REGULAR_SCORE_CAP = 95

    def calculate(self, risks: list, missing: list, visuals: list) -> dict:
        unique_risks = self._unique_risks(risks)
        if any(not is_aggregate_risk(risk.risk_type, risk.risk_name) for risk in unique_risks):
            unique_risks = [
                risk
                for risk in unique_risks
                if not is_aggregate_risk(risk.risk_type, risk.risk_name)
            ]

        risk_points = []
        clause_totals: dict[str, int] = {}
        for index, risk in enumerate(unique_risks):
            points = self.WEIGHTS[risk.risk_level]
            clause_key = self._clause_key(risk, index)
            clause_totals[clause_key] = clause_totals.get(clause_key, 0) + points
            risk_points.append(
                {
                    "name": risk.risk_name,
                    "risk_type": canonical_risk_type(risk.risk_type, risk.risk_name),
                    "level": risk.risk_level,
                    "confidence": risk.confidence,
                    "points": points,
                    "clause_number": risk.clause_number,
                }
            )

        clause_caps = [
            {"clause_number": key, "before": points, "after": self.CLAUSE_CAP}
            for key, points in clause_totals.items()
            if points > self.CLAUSE_CAP
        ]
        risk_score_after_clause_caps = sum(
            min(points, self.CLAUSE_CAP) for points in clause_totals.values()
        )

        missing_points = []
        seen_missing = set()
        for item in missing:
            missing_type = missing_type_for_result(item.name, item.reason)
            key = re.sub(r"\s+", "", item.name)
            if key in seen_missing:
                continue
            seen_missing.add(key)
            missing_points.append(
                {
                    "name": item.name,
                    "missing_type": missing_type,
                    "level": item.risk_level,
                    "points": self.MISSING_WEIGHTS[item.risk_level],
                }
            )
        # Candidate presence is not a legal risk; uncertainty/blank signature requires review.
        visual_points = [
            {
                "name": f"第{v.page_number}页 {v.finding_type} {v.status}",
                "points": 5 if v.status == "MISSING" else 2,
            }
            for v in visuals
            if v.status in {"MISSING", "UNCERTAIN"}
        ]
        base_score = sum(r["points"] for r in risk_points)
        raw = risk_score_after_clause_caps + sum(
            item["points"] for item in missing_points + visual_points
        )
        score = min(self.REGULAR_SCORE_CAP, round(raw))
        grade = (
            "低"
            if score <= 20
            else "较低"
            if score <= 40
            else "中等"
            if score <= 60
            else "较高"
            if score <= 80
            else "高"
        )
        return {
            "score": score,
            "grade": grade,
            "score_breakdown": {
                "risks": risk_points,
                "missing_clauses": missing_points,
                "visual": visual_points,
                "base_score": base_score,
                "high_count": sum(risk.risk_level == "HIGH" for risk in unique_risks),
                "medium_count": sum(risk.risk_level == "MEDIUM" for risk in unique_risks),
                "low_count": sum(risk.risk_level == "LOW" for risk in unique_risks),
                "clause_cap": self.CLAUSE_CAP,
                "clause_caps_applied": clause_caps,
                "risk_score_after_clause_caps": risk_score_after_clause_caps,
                "raw_total": raw,
                "final_score": score,
                "cap": self.REGULAR_SCORE_CAP,
                "formula_version": "v2-canonical-dedup",
            },
        }

    @staticmethod
    def _clause_key(risk, index: int) -> str:
        clause = re.sub(r"\s+", "", risk.clause_number or "")
        return clause or f"未编号条款-{risk.page_number or 0}-{index}"

    @staticmethod
    def _unique_risks(risks: list) -> list:
        unique = {}
        for risk in risks:
            canonical = canonical_risk_type(risk.risk_type, risk.risk_name)
            clause = re.sub(r"\s+", "", risk.clause_number or "")
            evidence = re.sub(r"\s+", "", risk.evidence or "")
            key = (canonical, clause or evidence)
            existing = unique.get(key)
            if existing is None or risk.confidence > existing.confidence:
                unique[key] = risk
        return list(unique.values())
