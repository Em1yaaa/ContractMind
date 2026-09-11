from difflib import SequenceMatcher

from app.core.errors import AppError
from app.llm.service import LLMService
from app.models import ClauseComparison, MissingClause
from app.schemas.domain import ComparisonResult


class StandardClauseMatcher:
    def candidates(self, standard, clauses: list) -> list:
        keywords = standard.keywords or [standard.name]
        scored = [(sum(keyword in clause.clause_text for keyword in keywords), clause) for clause in clauses]
        return [
            clause for score, clause in sorted(scored, key=lambda item: item[0], reverse=True) if score > 0
        ][:3]

    def compare(
        self, standards: list, clauses: list, kind: str, contract_id: int, version: int, llm: LLMService
    ) -> tuple[list[ClauseComparison], list[MissingClause], list[str]]:
        comparisons, missing, warnings = [], [], []
        for standard in standards:
            if not standard.enabled or standard.contract_type not in {"ALL", kind}:
                continue
            candidates = self.candidates(standard, clauses)
            actual = "\n".join(c.clause_text for c in candidates)[:7000]
            similarity = (
                round(SequenceMatcher(None, actual, standard.standard_text).ratio(), 4) if actual else 0
            )
            if not actual:
                result = ComparisonResult(
                    status="MISSING",
                    difference="未检索到匹配的条款候选。",
                    reason="按企业标准关键词检索；需确认同义表述及解析完整性。",
                    risk_level=standard.risk_level_if_missing,
                    suggestion=standard.standard_text,
                )
                if standard.required:
                    missing.append(
                        MissingClause(
                            contract_id=contract_id,
                            review_version=version,
                            name=standard.name,
                            category=standard.clause_category,
                            risk_level=standard.risk_level_if_missing,
                            reason="在已解析正文中未检索到企业要求的对应条款，建议人工确认并补充。",
                            recommended_clause=standard.standard_text,
                        )
                    )
            else:
                try:
                    result = llm.call(
                        "clause_comparison",
                        {"standard": standard.standard_text, "actual": actual, "name": standard.name},
                        ComparisonResult,
                    )
                except AppError as exc:
                    warnings.append(f"{standard.name} 语义比对失败 ({exc.code})；保留文本候选供人工复核")
                    result = ComparisonResult(
                        status="PARTIAL_MATCH",
                        difference="已找到候选，模型语义判断不可用。",
                        reason="仅保留确定性检索结果，不推断等价。",
                        risk_level="MEDIUM",
                        suggestion=standard.standard_text,
                    )
                if result.status == "MISSING" and standard.required:
                    missing.append(
                        MissingClause(
                            contract_id=contract_id,
                            review_version=version,
                            name=standard.name,
                            category=standard.clause_category,
                            risk_level=standard.risk_level_if_missing,
                            reason="已检索到关键词候选，但模型判断未覆盖标准要求；请结合左侧候选人工确认。",
                            recommended_clause=standard.standard_text,
                        )
                    )
            comparisons.append(
                ClauseComparison(
                    contract_id=contract_id,
                    review_version=version,
                    standard_clause_id=standard.id,
                    standard_name=standard.name,
                    standard_clause=standard.standard_text,
                    actual_clause=actual,
                    clause_number=", ".join(c.clause_number for c in candidates),
                    similarity_score=similarity,
                    **result.model_dump(),
                )
            )
        return comparisons, missing, warnings
