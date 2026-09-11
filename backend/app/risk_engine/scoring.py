class RiskScoreService:
    WEIGHTS = {"HIGH": 16, "MEDIUM": 7, "LOW": 2}
    MISSING_WEIGHTS = {"HIGH": 7, "MEDIUM": 4, "LOW": 2}

    def calculate(self, risks: list, missing: list, visuals: list) -> dict:
        risk_points = []
        for risk in risks:
            multiplier = 1.25 if risk.risk_type in {"UNLIMITED_LIABILITY", "AMOUNT_CONFLICT"} else 1
            points = round(self.WEIGHTS[risk.risk_level] * max(0.35, risk.confidence) * multiplier, 2)
            risk_points.append(
                {
                    "name": risk.risk_name,
                    "level": risk.risk_level,
                    "confidence": risk.confidence,
                    "points": points,
                }
            )
        missing_points = [
            {"name": item.name, "points": self.MISSING_WEIGHTS[item.risk_level]} for item in missing
        ]
        # Candidate presence is not a legal risk; uncertainty/blank signature requires review.
        visual_points = [
            {
                "name": f"第{v.page_number}页 {v.finding_type} {v.status}",
                "points": 5 if v.status == "MISSING" else 2,
            }
            for v in visuals
            if v.status in {"MISSING", "UNCERTAIN"}
        ]
        raw = sum(r["points"] for r in risk_points + missing_points + visual_points)
        score = min(100, round(raw))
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
                "raw_total": round(raw, 2),
                "cap": 100,
                "formula_version": "v1",
            },
        }
