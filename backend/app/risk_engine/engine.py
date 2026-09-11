import re

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.service import LLMService
from app.risk_engine.merger import RiskMerger
from app.risk_engine.rule_matcher import RuleMatcher
from app.schemas.domain import RiskResult
from app.services.text import TextChunker, locate_evidence


class HybridRiskEngine:
    def analyze(
        self, clauses: list, pages: list, rules: list, contract_type: str, llm: LLMService
    ) -> tuple[list, list[str], dict]:
        matcher = RuleMatcher()
        risks = matcher.match(clauses, rules, contract_type) + matcher.deterministic(clauses, rules)
        warnings = []
        provenance = {}
        settings = get_settings()
        groups, group, size = [], [], 0
        chunker = TextChunker(settings.llm_chunk_size, settings.llm_chunk_overlap)
        for clause in clauses:
            for chunk in chunker.split(clause.clause_text):
                if group and size + len(chunk) > settings.llm_chunk_size:
                    groups.append(group)
                    group, size = [], 0
                group.append({"clause_number": clause.clause_number, "clause_text": chunk})
                size += len(chunk)
        if group:
            groups.append(group)
        for group in groups:
            group_text = "\n".join(c["clause_text"] for c in group)
            relevant_rules = [
                {
                    "code": r.code,
                    "name": r.name,
                    "description": r.description,
                    "suggestion": r.suggestion_template,
                }
                for r in rules
                if r.enabled
                and (not r.applicable_contract_types or contract_type in r.applicable_contract_types)
                and any(k in group_text for k in r.keywords)
            ]
            try:
                result = llm.call(
                    "risk_analysis",
                    {"contract_type": contract_type, "clauses": group, "rules": relevant_rules},
                    RiskResult,
                )
                for risk in result.risks:

                    def compact(value: str) -> str:
                        return re.sub(r"\s+", "", value)

                    # Model output must be supported by the exact supplied chunk and a stored clause.
                    if not compact(risk.evidence) or compact(risk.evidence) not in compact(group_text):
                        warnings.append("丢弃一条无原文证据的模型风险")
                        continue
                    actual = next(
                        (
                            c
                            for c in clauses
                            if c.clause_number == risk.clause_number
                            and compact(risk.evidence) in compact(c.clause_text)
                        ),
                        None,
                    )
                    if actual is None:
                        actual = next(
                            (c for c in clauses if compact(risk.evidence) in compact(c.clause_text)), None
                        )
                    if actual is None:
                        continue
                    risk.original_clause, risk.clause_number = actual.clause_text, actual.clause_number
                    risk.page_number, risk.bbox = locate_evidence(
                        risk.evidence,
                        [p for p in pages if actual.page_start <= p.page_number <= actual.page_end],
                    )
                    risk.source = "LLM"
                    risks.append(risk)
                    provenance[(risk.risk_type, risk.clause_number)] = (
                        llm.last_call_id,
                        llm.last_provider,
                        llm.last_model,
                    )
            except AppError as exc:
                warnings.append(f"部分条款 AI 分析失败 ({exc.code})，已保留规则结果")
        for risk in risks:
            if not risk.bbox:
                risk.page_number, risk.bbox = locate_evidence(
                    risk.evidence, [p for p in pages if p.page_number == risk.page_number] or pages
                )
        return RiskMerger().merge(risks), warnings, provenance
