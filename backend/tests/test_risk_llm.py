import json
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.core.errors import AppError
from app.llm.base import LLMResponse
from app.llm.parsers.structured import StructuredOutputParser
from app.llm.providers.local import LocalLLMProvider
from app.llm.providers.mock import MockLLMProvider
from app.llm.service import LLMService
from app.models import LLMCallLog, RiskRule, StandardClause
from app.risk_engine.merger import RiskMerger
from app.risk_engine.rule_matcher import RuleMatcher
from app.risk_engine.scoring import RiskScoreService
from app.schemas.domain import Classification
from app.services.evaluation import evaluate_records
from app.services.standards import StandardClauseMatcher
from app.services.text import Clause


def clause(text, number="第一条"):
    return Clause(number, text[:10], text, 1, 1, 0, len(text))


def test_rule_matching_negation_merging_score(db):
    rules = list(db.scalars(select(RiskRule)))
    matcher = RuleMatcher()
    assert not matcher.match([clause("乙方不承担无限责任。")], rules, "PURCHASE")
    risks = matcher.match([clause("乙方承担无限责任。")], rules, "PURCHASE")
    assert risks[0].risk_type == "UNLIMITED_LIABILITY"
    copy = risks[0].model_copy(update={"source": "LLM", "confidence": 0.9})
    merged = RiskMerger().merge(risks + [copy])
    assert len(merged) == 1 and merged[0].source == "HYBRID"
    service = RiskScoreService()
    assert service.calculate(merged, [], []) == service.calculate(merged, [], [])
    assert service.calculate(merged * 20, [], [])["score"] == 15
    assert service.calculate([], [], [])["score"] == 0


def test_numeric_date_and_amount_rules(db):
    rules = list(db.scalars(select(RiskRule)))
    text = "履行开始日期：2027年01月01日\n履行结束日期：2026年01月01日\n合同金额：10万元\n合同总价：200000元"
    types = {r.risk_type for r in RuleMatcher().deterministic([clause(text)], rules)}
    assert {"DATE_LOGIC", "AMOUNT_CONFLICT"} <= types
    types = {
        r.risk_type
        for r in RuleMatcher().match([clause("违约金比例：50%。验收后180日内付款。")], rules, "PURCHASE")
    }
    assert {"EXCESSIVE_LIQUIDATED_DAMAGES", "LONG_PAYMENT_TERM"} <= types


def test_table_date_and_amount_conflicts(db):
    rules = list(db.scalars(select(RiskRule)))
    text = (
        "履行开始日期 | 2027年01月01日\n履行结束日期 | 2026年01月01日\n合同金额 | 10万元\n合同总价 | 200000元"
    )
    assert {r.risk_type for r in RuleMatcher().deterministic([clause(text)], rules)} == {
        "DATE_LOGIC",
        "AMOUNT_CONFLICT",
    }


def test_semantically_missing_required_standard_and_failure_fallback(db):
    from app.schemas.domain import ComparisonResult

    standard = db.scalar(select(StandardClause).where(StandardClause.code == "STD_DISPUTE"))
    llm = SimpleNamespace(
        call=lambda *args: ComparisonResult(
            status="MISSING",
            difference="仅有标题",
            reason="缺少约定",
            risk_level="MEDIUM",
            suggestion=standard.standard_text,
        )
    )
    comparisons, missing, warnings = StandardClauseMatcher().compare(
        [standard], [clause("争议解决（待补充）")], "PURCHASE", 999, 1, llm
    )
    assert comparisons[0].status == "MISSING" and len(missing) == 1 and not warnings

    def fail(*args):
        raise AppError("LLM_TIMEOUT", "连接超时", 503)

    llm.call = fail
    comparisons, missing, warnings = StandardClauseMatcher().compare(
        [standard], [clause("争议由人民法院处理")], "PURCHASE", 999, 1, llm
    )
    assert comparisons[0].status == "PARTIAL_MATCH" and not missing and warnings


@pytest.mark.parametrize("wrapper", ["{}", "```json\n{}\n```", "解释文字\n{}\n结束"])
def test_structured_parser_markdown_and_prose(wrapper):
    content = json.dumps(
        {"contract_type": "NDA", "confidence": 0.9, "reason": "标题", "evidence": "保密协议"}
    )
    assert StructuredOutputParser.parse(wrapper.format(content), Classification).contract_type == "NDA"


@pytest.mark.parametrize(
    "content",
    ["", "抱歉，无法回答", '{"contract_type":"FAKE"}', '{"confidence":"wrong"}', '{"contract_type":'],
)
def test_structured_parser_fails_without_fabrication(content):
    with pytest.raises(AppError):
        StructuredOutputParser.parse(content, Classification)


def test_mock_changes_with_input_and_local_allows_empty_key():
    provider = MockLLMProvider()
    values = []
    for text in ("采购合同", "劳动合同", "无法判断"):
        response = provider.chat(
            [
                {
                    "role": "user",
                    "content": json.dumps({"task": "contract_classification", "data": {"text": text}}),
                }
            ]
        )
        values.append(StructuredOutputParser.parse(response.content, Classification).contract_type)
    assert values == ["PURCHASE", "EMPLOYMENT", "OTHER"]
    local = LocalLLMProvider(
        Settings(_env_file=None, llm_provider="local", local_llm_model="deployed-model", local_llm_api_key="")
    )
    assert local.configured() and local.headers() == {}


def test_llm_schema_repair_and_call_log(db):
    class RepairProvider(MockLLMProvider):
        calls = 0

        def chat(self, messages, *, json_mode=False):
            self.calls += 1
            return LLMResponse("not-json") if self.calls == 1 else super().chat(messages, json_mode=json_mode)

    provider = RepairProvider()
    result = LLMService(db, provider=provider).call(
        "contract_classification", {"text": "采购合同"}, Classification
    )
    assert result.contract_type == "PURCHASE" and provider.calls == 2
    log = db.scalar(select(LLMCallLog))
    assert log.status == "SUCCESS" and log.prompt_version_id
    assert len(log.input_hash) == 64 and log.token_usage["total_tokens"] == 0


def test_transport_retry_and_truncation(monkeypatch):
    config = Settings(_env_file=None, llm_provider="local", local_llm_model="test", llm_max_retries=1)
    provider = LocalLLMProvider(config)
    seen = []

    def handler(request):
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(429, json={"error": "quota"})
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]}
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs)
    )
    monkeypatch.setattr("app.llm.providers.openai_compatible.time.sleep", lambda _: None)
    assert provider.chat([{"role": "user", "content": "test"}]).content == "{}"
    assert len(seen) == 2
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, json={"choices": [{"message": {"content": "partial"}, "finish_reason": "length"}]}
                )
            ),
            **kwargs,
        ),
    )
    with pytest.raises(AppError, match="截断"):
        provider.chat([])


def test_standard_matching_and_missing(db):
    standards = list(db.scalars(select(StandardClause)))
    matching = StandardClauseMatcher()
    dispute = next(s for s in standards if s.code == "STD_DISPUTE")
    assert matching.candidates(dispute, [clause("争议由人民法院处理。")])
    comparisons, missing, _ = matching.compare(standards, [], "PURCHASE", 999, 1, LLMService(db))
    assert all(c.status == "MISSING" for c in comparisons)
    assert any(m.name == "争议解决" for m in missing)


def test_evaluation_missing_predictions_reduce_recall():
    truth = [
        {"id": "a", "contract_type": "PURCHASE", "elements": {"party_a": "甲公司"}, "risks": ["A"]},
        {"id": "b", "contract_type": "NDA", "elements": {"party_a": "乙公司"}, "risks": ["B"]},
    ]
    prediction = [
        {"id": "a", "contract_type": "PURCHASE", "elements": {"party_a": "甲公司"}, "risks": ["A", "C"]}
    ]
    result = evaluate_records(truth, prediction)
    assert result["classification_accuracy"] == 0.5
    assert result["elements"]["recall"] == 0.5
    assert result["risks"]["precision"] == 0.5 and result["risks"]["recall"] == 0.5
    assert result["missing_predictions"] == ["b"]
