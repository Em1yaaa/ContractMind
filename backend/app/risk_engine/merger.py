from difflib import SequenceMatcher

from app.schemas.domain import RiskItem

LEVEL_WEIGHT = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}


class RiskMerger:
    def merge(self, risks: list[RiskItem]) -> list[RiskItem]:
        result: list[RiskItem] = []
        for candidate in risks:
            duplicate = next(
                (
                    risk
                    for risk in result
                    if risk.risk_type == candidate.risk_type
                    and risk.page_number == candidate.page_number
                    and (
                        risk.clause_number == candidate.clause_number
                        or SequenceMatcher(None, risk.original_clause, candidate.original_clause).ratio()
                        > 0.85
                    )
                ),
                None,
            )
            if duplicate is None:
                result.append(candidate.model_copy(deep=True))
                continue
            if {duplicate.source, candidate.source} == {"RULE", "LLM"} or candidate.source == "HYBRID":
                duplicate.source = "HYBRID"
            if candidate.confidence > duplicate.confidence:
                duplicate.confidence = candidate.confidence
                duplicate.reason = candidate.reason
            if len(candidate.evidence) > len(duplicate.evidence):
                duplicate.evidence = candidate.evidence
            duplicate.bbox = duplicate.bbox or candidate.bbox
            duplicate.risk_level = max(
                (duplicate.risk_level, candidate.risk_level), key=lambda level: LEVEL_WEIGHT[level]
            )
        return sorted(
            result,
            key=lambda risk: (-LEVEL_WEIGHT[risk.risk_level], risk.page_number or 0, risk.clause_number),
        )
