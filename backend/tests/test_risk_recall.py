import json
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.llm.providers.local import LocalLLMProvider
from app.llm.service import LLMService
from app.models import RiskRule
from app.risk_engine.candidates import evidence_for
from app.risk_engine.engine import HybridRiskEngine
from app.risk_engine.rule_matcher import RuleMatcher
from app.schemas.domain import RiskResult
from app.services.text import Clause


def clause(text, number="第1条"):
    return Clause(number, text[:40], text, 1, 1, 0, len(text))


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("承包人承担无上限责任。", "UNLIMITED_LIABILITY"),
        ("供货人赔偿责任总额不受任何限制。", "UNLIMITED_LIABILITY"),
        ("委托方有权随时终止合同。", "UNILATERAL_TERMINATION"),
        ("甲方自行判断项目是否通过验收。", "SUBJECTIVE_ACCEPTANCE"),
        ("对方对所有资料信息承担无限期保密义务，包括公开信息。", "OVERBROAD_CONFIDENTIALITY"),
        ("既有知识产权一并无偿转让给甲方。", "OVERBROAD_IP_OWNERSHIP"),
        ("验收合格后120个自然日内付款。", "LONG_PAYMENT_TERM"),
        ("违约方须支付合同金额40%的固定违约金。", "EXCESSIVE_LIQUIDATED_DAMAGES"),
    ],
)
def test_language_variants_keep_original_evidence(db, text, kind):
    rules = list(db.scalars(select(RiskRule)))
    findings = RuleMatcher().match([clause(text)], rules, "PURCHASE")
    risk = next(r for r in findings if r.risk_type == kind)
    assert risk.evidence in text
    if kind == "EXCESSIVE_LIQUIDATED_DAMAGES":
        assert "40%" in risk.reason and "50%" not in risk.reason


@pytest.mark.parametrize(
    "text",
    [
        "乙方不承担无上限责任。",
        "禁止要求乙方承担无限责任。",
        "甲方不得任意终止合同。",
        "甲方仅在乙方根本违约时可单方解除合同。",
        "双方的赔偿上限均不超过合同金额。",
        "违约金按合同金额5%计算。",
        "违约金不是50%，而是合同金额5%。",
        "本合同不适用40%的固定违约金。",
        "验收通过后20个自然日内付款。",
        "新增成果全部归甲方，乙方背景知识产权仍归乙方。",
        "保密内容仅限非公开信息，已公开信息和依法披露的信息除外。",
        "乙方不得对所有信息永久保密。",
    ],
)
def test_protective_clauses_do_not_become_risks(db, text):
    assert not RuleMatcher().match([clause(text)], list(db.scalars(select(RiskRule))), "PURCHASE")


def test_numeric_policy_respects_custom_threshold_and_disabled_rules(db):
    rule = db.scalar(select(RiskRule).where(RiskRule.code == "EXCESSIVE_LIQUIDATED_DAMAGES"))
    rule.regex_pattern = r"违约金[^。\n]{0,30}(?:[7-9]\d)\s*%"
    assert not evidence_for(rule, "违约方支付合同金额40%的违约金。")
    assert evidence_for(rule, "违约方支付合同金额80%的违约金。")
    rule.enabled = False
    assert not RuleMatcher().match([clause("违约金80%。")], [rule], "PURCHASE")


def risk(kind, evidence, number="第1条"):
    return {
        "risk_type": kind,
        "risk_name": "待核查风险",
        "risk_level": "HIGH",
        "clause_number": number,
        "evidence": evidence,
        "reason": "责任范围需核查",
        "potential_impact": "可能扩大成本",
        "suggestion": "明确合理边界",
        "suggested_clause": "双方协商合理责任边界。",
        "confidence": 0.9,
    }


class FakeLLM:
    def __init__(self, answer=None, error=None):
        self.requests = []
        self.answer = answer
        self.error = error

    def call_many(self, requests, *, max_workers):
        self.requests.extend(requests)
        outcomes = []
        for request in requests:
            recheck = request.name == "risk_recheck"
            outcomes.append(
                SimpleNamespace(
                    result=None
                    if recheck and self.error
                    else RiskResult(risks=self.answer or [] if recheck else []),
                    error=self.error if recheck else None,
                    call_id=len(self.requests),
                    provider="mock",
                    model="mock",
                )
            )
        return outcomes


def test_regex_only_rules_reach_model_and_missing_findings_are_rechecked(db):
    rules = list(db.scalars(select(RiskRule)))
    text = "验收后120个自然日内付款。"
    llm = FakeLLM([risk("LONG_PAYMENT_TERM", text)])
    risks, warnings, provenance = HybridRiskEngine().analyze([clause(text)], [], rules, "PURCHASE", llm)
    assert any(r["canonical_type"] == "LONG_PAYMENT_TERM" for r in llm.requests[0].payload["rules"])
    assert next(r for r in llm.requests[0].payload["rules"] if r["canonical_type"] == "LONG_PAYMENT_TERM")[
        "regex_pattern"
    ]
    assert [r.name for r in llm.requests] == ["risk_analysis", "risk_recheck"]
    assert len(risks) == 1 and risks[0].source == "HYBRID"
    assert provenance[("LONG_PAYMENT_TERM", "第1条")][1] == "mock"
    assert not warnings


def test_recheck_is_bounded_and_errors_are_visible(db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_risk_recheck_max_batches", 1)
    monkeypatch.setattr(settings, "llm_risk_recheck_max_clauses", 2)
    llm = FakeLLM(error=AppError("LLM_TIMEOUT", "超时"))
    clauses = [clause("乙方承担无上限责任。", f"第{i}条") for i in range(8)]
    results, warnings, _ = HybridRiskEngine().analyze(
        clauses, [], list(db.scalars(select(RiskRule))), "PURCHASE", llm
    )
    rechecks = [r for r in llm.requests if r.name == "risk_recheck"]
    assert len(rechecks) == 1 and len(rechecks[0].payload["clauses"]) == 2
    assert any("调用上限" in w for w in warnings)
    assert any("LLM_TIMEOUT" in w for w in warnings)
    assert results and all(r.source == "RULE" for r in results)


def test_recheck_preserves_character_budget_and_normal_clauses_add_no_calls(db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_risk_batch_max_chars", 500)
    llm = FakeLLM()
    rules = list(db.scalars(select(RiskRule)))
    clauses = [clause("乙方承担无上限责任。" + "履行安排。" * 120), clause("承包人承担无上限责任。", "第2条")]
    _, warnings, _ = HybridRiskEngine().analyze(clauses, [], rules, "PURCHASE", llm)
    checks = [r for r in llm.requests if r.name == "risk_recheck"]
    assert checks
    assert all(
        sum(len(c["clause_text"]) for c in r.payload["clauses"]) + sum(map(len, r.payload["context"])) <= 500
        for r in checks
    )
    assert any("候选条款需人工复核" in w for w in warnings)
    normal = FakeLLM()
    HybridRiskEngine().analyze([clause("按客观标准验收后20日内付款。")], [], rules, "PURCHASE", normal)
    assert [r.name for r in normal.requests] == ["risk_analysis"]


def test_aggregate_assessment_does_not_trigger_model_recheck():
    policy = SimpleNamespace(
        code="RIGHTS_OBLIGATIONS_IMBALANCE", name="整体失衡", enabled=True,
        applicable_contract_types=[], keywords=["全部权利"], regex_pattern="",
        category="权利义务", default_level="HIGH", description="应逐项核对具体风险",
        suggestion_template="合理分配双方权利义务。",
    )
    llm = FakeLLM()
    HybridRiskEngine().analyze([clause("甲方享有全部权利，乙方承担全部义务。")], [], [policy], "PURCHASE", llm)
    assert [r.name for r in llm.requests] == ["risk_analysis"]


@pytest.mark.parametrize(
    ("kind", "evidence"),
    [
        ("UNLIMITED_LIABILITY", "凭空生成的风险句子"),
        ("OVERBROAD_CONFIDENTIALITY", "乙方承担无上限责任。"),
    ],
)
def test_recheck_rejects_invented_evidence_and_out_of_scope_types(db, kind, evidence):
    llm = FakeLLM([risk(kind, evidence)])
    results, warnings, provenance = HybridRiskEngine().analyze(
        [clause("乙方承担无上限责任。")], [], list(db.scalars(select(RiskRule))), "PURCHASE", llm
    )
    assert not provenance and all(r.source == "RULE" for r in results)
    assert warnings


def test_local_has_independent_json_and_risk_thinking_policy(db, monkeypatch):
    captured = {}
    original = httpx.Client

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"risks":[]}'}, "finish_reason": "stop"}]}
        )

    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    provider = LocalLLMProvider(
        Settings(_env_file=None, local_llm_model="test", local_llm_supports_thinking=True)
    )
    assert provider.capabilities.supports_json is False
    LLMService(db, provider=provider).call("risk_analysis", {"clauses": []}, RiskResult)
    assert "response_format" not in captured
    assert captured["chat_template_kwargs"] == {"enable_thinking": False}
    assert captured["max_tokens"] == 2200
    assert get_settings().generation_options_for("risk_analysis", "qwen")["enable_thinking"] is True
