import re
from difflib import SequenceMatcher

from app.risk_engine.evidence import trim_evidence
from app.risk_engine.taxonomy import (
    canonical_risk_name,
    canonical_risk_type,
    is_aggregate_risk,
)
from app.schemas.domain import RiskItem

LEVEL_WEIGHT = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}


class RiskMerger:
    def merge(self, risks: list[RiskItem]) -> list[RiskItem]:
        result: list[RiskItem] = []
        for raw_candidate in risks:
            candidate = self._canonical_copy(raw_candidate)
            duplicate = next(
                (risk for risk in result if self._same_finding(risk, candidate)),
                None,
            )
            if duplicate is None:
                result.append(candidate)
                continue
            self._merge_fields(duplicate, candidate)

        if any(not is_aggregate_risk(risk.risk_type, risk.risk_name) for risk in result):
            result = [
                risk for risk in result if not is_aggregate_risk(risk.risk_type, risk.risk_name)
            ]
        return sorted(
            result,
            key=lambda risk: (
                -LEVEL_WEIGHT[risk.risk_level],
                risk.page_number or 0,
                risk.clause_number,
                risk.risk_type,
            ),
        )

    @staticmethod
    def _canonical_copy(candidate: RiskItem) -> RiskItem:
        item = candidate.model_copy(deep=True)
        item.risk_type = canonical_risk_type(item.risk_type, item.risk_name)
        item.risk_name = canonical_risk_name(item.risk_type, item.risk_name)
        if item.matched_rule:
            item.matched_rule = canonical_risk_type(item.matched_rule)
        item.evidence = trim_evidence(item.evidence, item.original_clause, item.risk_type)
        return item

    @classmethod
    def _same_finding(cls, left: RiskItem, right: RiskItem) -> bool:
        if left.risk_type != right.risk_type:
            return False
        same_clause = bool(
            left.clause_number
            and right.clause_number
            and cls._compact(left.clause_number) == cls._compact(right.clause_number)
        )
        evidence_overlap = cls._overlap(left.evidence, right.evidence) >= 0.68
        source_overlap = cls._overlap(left.original_clause, right.original_clause) >= 0.78
        semantic_overlap = max(
            cls._overlap(left.risk_name, right.risk_name),
            cls._overlap(left.reason, right.reason),
        ) >= 0.55
        location_match = left.page_number == right.page_number or same_clause
        return location_match and (
            same_clause or evidence_overlap or (source_overlap and semantic_overlap)
        )

    @staticmethod
    def _source_set(source: str) -> set[str]:
        return {"RULE", "LLM"} if source == "HYBRID" else {source}

    @classmethod
    def _merge_fields(cls, target: RiskItem, candidate: RiskItem) -> None:
        target_sources = cls._source_set(target.source)
        candidate_sources = cls._source_set(candidate.source)
        sources = target_sources | candidate_sources
        if "RULE" in sources and "LLM" in sources:
            target.source = "HYBRID"
        elif "HYBRID" in {target.source, candidate.source}:
            target.source = "HYBRID"

        target.risk_level = max(
            (target.risk_level, candidate.risk_level), key=lambda level: LEVEL_WEIGHT[level]
        )
        target.risk_name = cls._more_specific_title(target, candidate)
        target.evidence = cls._best_evidence(target.evidence, candidate.evidence)

        candidate_has_llm = "LLM" in candidate_sources
        target_has_llm = "LLM" in target_sources
        if candidate_has_llm and not target_has_llm:
            for field in ("reason", "potential_impact", "suggestion", "suggested_clause"):
                value = getattr(candidate, field)
                if value:
                    setattr(target, field, value)
        elif candidate_has_llm == target_has_llm and candidate.confidence > target.confidence:
            for field in ("reason", "potential_impact", "suggestion", "suggested_clause"):
                value = getattr(candidate, field)
                if value:
                    setattr(target, field, value)

        maximum = max(target.confidence, candidate.confidence)
        target.confidence = min(0.98, maximum + (0.03 if {"RULE", "LLM"} <= sources else 0))
        target.bbox = target.bbox or candidate.bbox
        target.page_number = target.page_number or candidate.page_number
        target.matched_rule = target.matched_rule or candidate.matched_rule

    @classmethod
    def _more_specific_title(cls, target: RiskItem, candidate: RiskItem) -> str:
        def score(item: RiskItem) -> tuple[int, int]:
            canonical = canonical_risk_name(item.risk_type, "")
            detail = len(cls._compact(item.risk_name))
            return (int(item.risk_name != canonical) + int(item.source in {"LLM", "HYBRID"}), detail)

        return max((target, candidate), key=score).risk_name

    @classmethod
    def _best_evidence(cls, left: str, right: str) -> str:
        def quality(value: str) -> tuple[int, int, int]:
            compact = cls._compact(value)
            complete = int(
                len(compact) >= 8
                and bool(
                    re.search(
                        r"(?:甲方|乙方|双方|一方|违约金|付款|验收|责任|知识产权|保密)",
                        value,
                    )
                )
            )
            bounded = int(value.rstrip().endswith(("。", "！", "？", "；", ";")))
            return complete, bounded, -len(compact)

        return max((left, right), key=quality)

    @staticmethod
    def _compact(value: str) -> str:
        return re.sub(r"\s+", "", value or "")

    @classmethod
    def _overlap(cls, left: str, right: str) -> float:
        a, b = cls._compact(left), cls._compact(right)
        if not a or not b:
            return 0
        if a in b or b in a:
            return min(len(a), len(b)) / max(len(a), len(b))
        return SequenceMatcher(None, a, b).ratio()
