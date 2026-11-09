import re
from types import SimpleNamespace

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.service import LLMCallRequest, LLMService
from app.risk_engine.candidates import FOCUS, applies, evidence_for, relevant, rule_payload
from app.risk_engine.evidence import trim_evidence, trim_risk_context
from app.risk_engine.merger import RiskMerger
from app.risk_engine.rule_matcher import RuleMatcher
from app.risk_engine.taxonomy import canonical_risk_type, is_aggregate_risk
from app.schemas.domain import RiskResult
from app.services.text import TextChunker, locate_evidence


class HybridRiskEngine:
    def analyze(
        self, clauses: list, pages: list, rules: list, contract_type: str, llm: LLMService
    ) -> tuple[list, list[str], dict]:
        matcher = RuleMatcher()
        rules_by_code = {
            code: rule for rule in rules for code in {rule.code, canonical_risk_type(rule.code, rule.name)}
        }
        risks = matcher.match(clauses, rules, contract_type) + matcher.deterministic(clauses, rules)
        warnings: list[str] = []
        provenance = {}
        seen_model = set()
        settings = get_settings()
        groups = self._batches(clauses)
        requests = []
        for index, group in enumerate(groups, start=1):
            group_text = "\n".join(item["clause_text"] for item in group)
            relevant_rules = [
                rule_payload(rule)
                for rule in rules
                if applies(rule, contract_type) and relevant(rule, group_text)
            ]
            requests.append(
                LLMCallRequest(
                    "risk_analysis",
                    {
                        "contract_type": contract_type,
                        "clauses": group,
                        "rules": relevant_rules,
                    },
                    RiskResult,
                    batch_index=index,
                    batch_count=len(groups),
                )
            )

        def consume(group, outcome, batch_index, targets=None):
            group_text = "\n".join(item["clause_text"] for item in group)
            if outcome.error:
                warnings.append(
                    f"第 {batch_index} 批{'定向复核' if targets else '条款 AI 分析'}失败 "
                    f"({outcome.error.code})，已保留规则结果"
                )
                return
            for risk in outcome.result.risks:
                if not self._compact(risk.evidence) or self._compact(risk.evidence) not in self._compact(
                    group_text
                ):
                    warnings.append("丢弃一条无原文证据的模型风险")
                    continue
                actual = next(
                    (
                        clause
                        for clause in clauses
                        if clause.clause_number == risk.clause_number
                        and self._compact(risk.evidence) in self._compact(clause.clause_text)
                    ),
                    None,
                )
                if actual is None:
                    actual = next(
                        (
                            clause
                            for clause in clauses
                            if self._compact(risk.evidence) in self._compact(clause.clause_text)
                        ),
                        None,
                    )
                if actual is None:
                    continue
                kind = canonical_risk_type(risk.risk_type, risk.risk_name)
                if targets is not None and kind not in targets.get(actual.clause_number, set()):
                    warnings.append("丢弃一条超出定向复核范围的模型风险")
                    continue
                risk.original_clause = trim_risk_context(actual.clause_text, risk.evidence)
                risk.clause_number = actual.clause_number
                matched_rule = rules_by_code.get(risk.matched_rule or risk.risk_type)
                if risk.category == "其他" and matched_rule:
                    risk.category = matched_rule.category
                risk.risk_type = canonical_risk_type(risk.risk_type, risk.risk_name)
                if risk.matched_rule:
                    risk.matched_rule = canonical_risk_type(risk.matched_rule)
                risk.evidence = trim_evidence(risk.evidence, risk.original_clause, risk.risk_type)
                risk.page_number, risk.bbox = locate_evidence(
                    risk.evidence,
                    [page for page in pages if actual.page_start <= page.page_number <= actual.page_end],
                )
                risk.source = "LLM"
                risks.append(risk)
                seen_model.add((risk.risk_type, risk.clause_number))
                provenance[(risk.risk_type, risk.clause_number)] = (
                    outcome.call_id,
                    outcome.provider,
                    outcome.model,
                )

        outcomes = self._call_requests(llm, requests, settings.llm_risk_max_concurrency)
        for batch_index, (group, outcome) in enumerate(zip(groups, outcomes, strict=True), start=1):
            consume(group, outcome, batch_index)
        if settings.llm_risk_recheck_enabled and settings.llm_risk_recheck_max_batches:
            rechecks, skipped = self._rechecks(clauses, rules, contract_type, seen_model)
            if skipped:
                warnings.append(f"定向复核已达调用上限，另有{skipped}个候选条款需人工复核")
            checked = self._call_requests(llm, rechecks, settings.llm_risk_max_concurrency)
            for index, (request, outcome) in enumerate(zip(rechecks, checked, strict=True), 1):
                targets = {
                    item["clause_number"]: set(item["risk_types"]) for item in request.payload["targets"]
                }
                consume(request.payload["clauses"], outcome, index, targets)
        for risk in risks:
            if not risk.bbox:
                risk.page_number, risk.bbox = locate_evidence(
                    risk.evidence,
                    [page for page in pages if page.page_number == risk.page_number] or pages,
                )
        return RiskMerger().merge(risks), list(dict.fromkeys(warnings)), provenance

    @staticmethod
    def _call_requests(llm, requests, workers):
        if not requests:
            return []
        if hasattr(llm, "call_many"):
            return llm.call_many(requests, max_workers=workers)
        outcomes = []
        for request in requests:
            try:
                result = llm.call(request.name, request.payload, request.schema)
                outcomes.append(
                    SimpleNamespace(
                        result=result,
                        error=None,
                        call_id=getattr(llm, "last_call_id", None),
                        provider=getattr(llm, "last_provider", "unknown"),
                        model=getattr(llm, "last_model", "unknown"),
                    )
                )
            except AppError as exc:
                outcomes.append(SimpleNamespace(result=None, error=exc))
        return outcomes

    @staticmethod
    def _rechecks(clauses, rules, contract_type, seen):
        settings = get_settings()
        candidates = []
        for index, clause in enumerate(clauses):
            kinds = sorted(
                {
                    canonical_risk_type(rule.code, rule.name)
                    for rule in rules
                    if applies(rule, contract_type)
                    and not is_aggregate_risk(canonical_risk_type(rule.code, rule.name))
                    and (canonical_risk_type(rule.code, rule.name), clause.clause_number) not in seen
                    and evidence_for(rule, clause.clause_text)
                }
            )
            if kinds:
                context = [
                    c.clause_text[:250] for c in clauses[max(0, index - 1) : index + 2] if c is not clause
                ]
                candidates.append((clause, kinds, context))
        # Prioritize multi-dimensional clauses; cap work independently of length.
        candidates.sort(key=lambda item: -len(item[1]))
        size = settings.llm_risk_recheck_max_clauses
        groups = []
        current = []
        chars = 0
        max_chars = settings.llm_risk_batch_max_chars
        for item in candidates:
            length = len(item[0].clause_text)
            if length > max_chars:
                continue
            if current and (len(current) >= size or chars + length > max_chars):
                groups.append(current)
                current, chars = [], 0
            current.append(item)
            chars += length
        if current:
            groups.append(current)
        groups = groups[: settings.llm_risk_recheck_max_batches]
        skipped = len(candidates) - sum(len(group) for group in groups)
        requests = []
        for index, group in enumerate(groups, 1):
            remaining = max_chars - sum(len(c.clause_text) for c, _, _ in group)
            context = []
            for _, _, neighbors in group:
                for neighbor in neighbors:
                    if len(neighbor) <= remaining:
                        context.append(neighbor)
                        remaining -= len(neighbor)
            requests.append(
                LLMCallRequest(
                    "risk_recheck",
                    {
                        "contract_type": contract_type,
                        "clauses": [
                            {"clause_number": c.clause_number, "clause_text": c.clause_text}
                            for c, _, _ in group
                        ],
                        "targets": [
                            {
                                "clause_number": c.clause_number,
                                "risk_types": kinds,
                                "checks": [FOCUS.get(kind, kind) for kind in kinds],
                            }
                            for c, kinds, _ in group
                        ],
                        "context": context,
                    },
                    RiskResult,
                    batch_index=index,
                    batch_count=len(groups),
                )
            )
        return requests, skipped

    @staticmethod
    def _compact(value: str) -> str:
        return re.sub(r"\s+", "", value)

    @staticmethod
    def _batches(clauses: list) -> list[list[dict]]:
        settings = get_settings()
        overlap = min(settings.llm_chunk_overlap, settings.llm_risk_batch_max_chars // 4)
        chunker = TextChunker(settings.llm_risk_batch_max_chars, overlap)
        units = [
            {"clause_number": clause.clause_number, "clause_text": chunk}
            for clause in clauses
            for chunk in chunker.split(clause.clause_text)
            if chunk.strip()
        ]
        batches: list[list[dict]] = []
        current: list[dict] = []
        current_chars = 0
        for unit in units:
            unit_chars = len(unit["clause_text"])
            if current and (
                len(current) >= settings.llm_risk_batch_max_clauses
                or current_chars + unit_chars > settings.llm_risk_batch_max_chars
            ):
                batches.append(current)
                current, current_chars = [], 0
            current.append(unit)
            current_chars += unit_chars
        if current:
            batches.append(current)
        return batches
