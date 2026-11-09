import json
import logging
import threading
import time
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import JsonFormatter
from app.llm.base import LLMResponse
from app.llm.providers.local import LocalLLMProvider
from app.llm.providers.mock import MockLLMProvider
from app.llm.providers.qwen import QwenLLMProvider
from app.llm.service import LLMCallRequest, LLMService
from app.models import LLMCallLog, StandardClause
from app.risk_engine.engine import HybridRiskEngine
from app.schemas.domain import (
    Classification,
    ComparisonResult,
    RiskResult,
)
from app.services.pipeline import ReviewPipeline
from app.services.standards import StandardClauseMatcher
from app.services.text import Clause
from tests.helpers import review, upload_docx


def make_clause(number: int, text: str) -> Clause:
    return Clause(f"第{number}条", text[:20], text, 1, 1, 0, len(text))


def test_task_token_budgets_are_centralized_and_logged(db):
    settings = get_settings()
    expected = {
        "contract_classification": 1000,
        "element_extraction": 2000,
        "risk_analysis": 2200,
        "clause_comparison": 900,
        "review_summary": 1400,
    }
    assert {name: settings.max_tokens_for(name) for name in expected} == expected

    LLMService(db).call(
        "contract_classification",
        {"text": "采购合同"},
        Classification,
        batch_index=1,
        batch_count=1,
    )
    log = db.scalar(select(LLMCallLog))
    assert log.token_usage["max_tokens"] == 1000
    assert log.token_usage["input_chars"] > 0
    assert log.token_usage["batch_index"] == log.token_usage["batch_count"] == 1
    assert log.token_usage["retry_count"] == 0
    assert log.token_usage["enable_thinking"] is None
    assert log.token_usage["max_completion_tokens"] is None


@pytest.mark.parametrize(
    ("task_name", "enabled", "max_completion_tokens", "thinking_budget"),
    [
        ("contract_classification", False, 1000, None),
        ("element_extraction", False, 2000, None),
        ("clause_comparison", False, 900, None),
        ("review_summary", False, 1400, None),
        ("visual_compliance", False, 800, None),
        ("risk_analysis", True, 3200, 1000),
        ("contract_chat", True, 3000, 1200),
    ],
)
def test_qwen_task_thinking_policy_reaches_request(
    monkeypatch, task_name, enabled, max_completion_tokens, thinking_budget
):
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    settings = Settings(
        _env_file=None,
        llm_provider="qwen",
        qwen_api_key="test-key",
        qwen_model="qwen3.8-max",
    )
    provider = QwenLLMProvider(settings)
    provider.chat(
        [{"role": "user", "content": "test"}],
        **settings.generation_options_for(task_name),
    )
    assert captured["enable_thinking"] is enabled
    assert captured["max_completion_tokens"] == max_completion_tokens
    assert "max_tokens" not in captured
    if thinking_budget is None:
        assert "thinking_budget" not in captured
    else:
        assert captured["thinking_budget"] == thinking_budget


def test_task_budget_reaches_openai_compatible_request(db, monkeypatch):
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "contract_type": "PURCHASE",
                                    "confidence": 0.9,
                                    "reason": "标题证据",
                                    "evidence": "采购合同",
                                },
                                ensure_ascii=False,
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    provider = LocalLLMProvider(
        Settings(_env_file=None, llm_provider="local", local_llm_model="test-model")
    )
    LLMService(db, provider=provider).call(
        "contract_classification", {"text": "采购合同"}, Classification
    )
    assert captured["max_tokens"] == 1000
    assert "max_completion_tokens" not in captured
    assert "enable_thinking" not in captured


def test_qwen_reasoning_usage_is_split_and_logged(db, monkeypatch):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": '{"risks":[]}'}, "finish_reason": "stop"}
                ],
                "usage": {
                    "prompt_tokens": 500,
                    "completion_tokens": 1300,
                    "total_tokens": 1800,
                    "completion_tokens_details": {"reasoning_tokens": 800},
                },
            },
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    provider = QwenLLMProvider(
        Settings(
            _env_file=None,
            llm_provider="qwen",
            qwen_api_key="test-key",
            qwen_model="qwen3.8-max",
        )
    )
    LLMService(db, provider=provider).call("risk_analysis", {"clauses": []}, RiskResult)
    log = db.scalar(select(LLMCallLog))
    assert log.token_usage["reasoning_tokens"] == 800
    assert log.token_usage["final_output_tokens"] == 500
    assert log.token_usage["enable_thinking"] is True
    assert log.token_usage["thinking_budget"] == 1000
    assert log.token_usage["max_completion_tokens"] == 3200


def test_qwen_truncation_keeps_usage_and_fails_safely(db, monkeypatch):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": '{"risks":['}, "finish_reason": "length"}
                ],
                "usage": {
                    "prompt_tokens": 500,
                    "completion_tokens": 3200,
                    "total_tokens": 3700,
                    "completion_tokens_details": {"reasoning_tokens": 1000},
                },
            },
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    provider = QwenLLMProvider(
        Settings(
            _env_file=None,
            llm_provider="qwen",
            qwen_api_key="test-key",
            qwen_model="qwen3.8-max",
        )
    )
    with pytest.raises(AppError) as error:
        LLMService(db, provider=provider).call("risk_analysis", {"clauses": []}, RiskResult)
    assert error.value.code == "LLM_TRUNCATED"
    log = db.scalar(select(LLMCallLog))
    assert log.status == "FAILED" and log.error_code == "LLM_TRUNCATED"
    assert log.token_usage["reasoning_tokens"] == 1000
    assert log.token_usage["final_output_tokens"] == 2200


def test_element_prompt_accepts_only_present_concise_items(db):
    class ConciseProvider(MockLLMProvider):
        def __init__(self):
            super().__init__()
            self.messages = []

        def chat(self, messages, *, json_mode=False):
            self.messages = messages
            return LLMResponse(
                json.dumps(
                    {
                        "elements": [
                            {
                                "key": "party_a",
                                "value": "甲公司",
                                "source_text": "甲方：甲公司",
                                "confidence": 0.96,
                            }
                        ]
                    },
                    ensure_ascii=False,
                )
            )

    provider = ConciseProvider()
    service = LLMService(db, provider=provider)
    elements = ReviewPipeline._elements("采购合同\n甲方：甲公司", [], service, [])
    present = [item for item in elements if item["value"] is not None]
    assert len(present) == 1
    assert present[0]["key"] == "party_a" and present[0]["value"] == "甲公司"
    assert present[0]["source_text"] == "甲方：甲公司" and present[0]["label"]
    assert "缺失项不要输出" in provider.messages[0]["content"]


def test_risk_batches_merge_successes_and_keep_timeout_degraded(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_risk_batch_max_clauses", 4)
    monkeypatch.setattr(settings, "llm_risk_batch_max_chars", 4500)
    monkeypatch.setattr(settings, "llm_risk_max_concurrency", 2)
    clauses = [make_clause(i, f"第{i}条 付款与责任安排{i}。") for i in range(1, 10)]
    for item in clauses:
        item.clause_number = "付款安排"

    class FakeLLM:
        def __init__(self):
            self.requests = []

        def call_many(self, requests, *, max_workers):
            self.requests = requests
            assert max_workers == 2
            outcomes = []
            for index, request in enumerate(requests):
                if index == 0:
                    outcomes.append(
                        SimpleNamespace(
                            result=None,
                            error=AppError("LLM_TIMEOUT", "超时"),
                            warning=None,
                        )
                    )
                    continue
                evidence = request.payload["clauses"][0]["clause_text"]
                outcomes.append(
                    SimpleNamespace(
                        result=RiskResult(
                            risks=[
                                {
                                    "risk_type": "AI_PAYMENT_RISK",
                                    "risk_name": "付款风险",
                                    "category": "付款",
                                    "risk_level": "MEDIUM",
                                    "evidence": evidence,
                                    "clause_number": request.payload["clauses"][0][
                                        "clause_number"
                                    ],
                                    "reason": "付款边界需确认",
                                    "potential_impact": "可能发生争议",
                                    "suggestion": "明确付款条件",
                                    "suggested_clause": "双方按验收结果付款。",
                                    "confidence": 0.8,
                                }
                            ]
                        ),
                        error=None,
                        warning=None,
                        call_id=index,
                        provider="mock",
                        model="mock",
                    )
                )
            return outcomes

    llm = FakeLLM()
    risks, warnings, provenance = HybridRiskEngine().analyze(clauses, [], [], "PURCHASE", llm)
    assert len(llm.requests) == 3
    assert all(len(request.payload["clauses"]) <= 4 for request in llm.requests)
    assert all(request.batch_count == 3 for request in llm.requests)
    assert len(risks) == 1 and len(provenance) == 1
    assert any("LLM_TIMEOUT" in warning for warning in warnings)


def test_comparison_calls_are_bounded_and_db_session_stays_on_main_thread(db, monkeypatch):
    class ConcurrentProvider(MockLLMProvider):
        def __init__(self):
            super().__init__()
            self.lock = threading.Lock()
            self.active = 0
            self.max_active = 0
            self.thread_ids = set()

        def chat(self, messages, *, json_mode=False):
            with self.lock:
                self.active += 1
                self.max_active = max(self.max_active, self.active)
                self.thread_ids.add(threading.get_ident())
            time.sleep(0.025)
            try:
                return super().chat(messages, json_mode=json_mode)
            finally:
                with self.lock:
                    self.active -= 1

    main_thread = threading.get_ident()
    provider = ConcurrentProvider()
    service = LLMService(db, provider=provider)
    for method_name in ("scalar", "add", "flush", "commit"):
        original = getattr(db, method_name)

        def guarded(*args, _original=original, **kwargs):
            assert threading.get_ident() == main_thread
            return _original(*args, **kwargs)

        monkeypatch.setattr(db, method_name, guarded)

    requests = [
        LLMCallRequest(
            "clause_comparison",
            {"standard": "双方应按期付款。", "actual": f"第{i}条 双方按期付款。", "name": f"付款{i}"},
            ComparisonResult,
            batch_index=i,
            batch_count=6,
        )
        for i in range(1, 7)
    ]
    outcomes = service.call_many(requests, max_workers=3)
    assert all(outcome.error is None for outcome in outcomes)
    assert provider.max_active == 3
    assert provider.thread_ids and main_thread not in provider.thread_ids
    assert db.scalar(select(func.count()).select_from(LLMCallLog)) == 6


def test_standard_matcher_requests_bounded_concurrency(db):
    standards = list(db.scalars(select(StandardClause)))

    class FakeLLM:
        def __init__(self):
            self.max_workers = None

        def call_many(self, requests, *, max_workers):
            self.max_workers = max_workers
            return [
                SimpleNamespace(
                    result=ComparisonResult(
                        status="MATCH",
                        difference="无实质差异",
                        reason="覆盖标准要求",
                        risk_level="LOW",
                        suggestion="保持现有条款",
                    ),
                    error=None,
                )
                for _ in requests
            ]

    llm = FakeLLM()
    StandardClauseMatcher().compare(
        standards,
        [make_clause(1, "争议由人民法院处理。付款应在验收后完成。")],
        "PURCHASE",
        999,
        1,
        llm,
    )
    assert llm.max_workers == get_settings().llm_comparison_max_concurrency == 3


def test_summary_payload_is_compact_and_prioritized():
    risks = [
        SimpleNamespace(
            risk_name=f"风险{i}",
            risk_level="HIGH" if i % 3 == 0 else "LOW",
            reason="原因" * 200,
        )
        for i in range(30)
    ]
    payload = ReviewPipeline._summary_payload(
        "PURCHASE",
        88,
        [{"key": f"k{i}", "value": None if i % 2 else str(i)} for i in range(30)],
        risks,
        [SimpleNamespace(name=f"缺失{i}", risk_level="MEDIUM") for i in range(20)],
        [
            SimpleNamespace(finding_type="SEAL", status="UNCERTAIN", reason="待确认" * 100)
            for _ in range(20)
        ],
        [
            SimpleNamespace(standard_name=f"标准{i}", status="DEVIATION")
            for i in range(20)
        ],
    )
    assert len(payload["elements"]) <= 19
    assert len(payload["risks"]) == 12
    assert payload["risks"][0]["risk_level"] == "HIGH"
    assert max(len(item["reason"]) for item in payload["risks"]) == 180
    assert len(payload["missing"]) == len(payload["visual"]) == 8
    assert len(payload["deviations"]) == 10


@pytest.mark.parametrize("failure_code", ["LLM_TIMEOUT", "LLM_TRUNCATED"])
def test_model_failure_marks_stage_degraded_and_review_completes(
    authorized, monkeypatch, failure_code
):
    original = MockLLMProvider.chat
    lock = threading.Lock()
    failed = False

    def fail_one_risk(self, messages, *, json_mode=False):
        nonlocal failed
        request = next(
            (
                json.loads(message["content"])
                for message in messages
                if message["role"] == "user"
                and isinstance(message["content"], str)
                and message["content"].startswith('{"task"')
            ),
            {},
        )
        if request.get("task") == "risk_analysis":
            with lock:
                if not failed:
                    failed = True
                    raise AppError(failure_code, "模拟风险批次失败")
        return original(self, messages, json_mode=json_mode)

    monkeypatch.setattr(MockLLMProvider, "chat", fail_one_risk)
    contract = upload_docx(authorized)
    result = review(authorized, contract["id"])
    task = result["task"]
    stages = task["result_snapshot"]["stage_results"]
    assert result["status"] == "COMPLETED" and task["status"] == "SUCCESS"
    assert stages["RISK_ANALYSIS"]["status"] == "DEGRADED"
    assert stages["PARSE"]["status"] == "SUCCESS"
    assert all(item["status"] in {"SUCCESS", "DEGRADED", "FAILED"} for item in stages.values())
    assert task["started_at"] and task["finished_at"]
    assert result["risks"]


def test_fatal_stage_is_recorded_as_failed(authorized, monkeypatch):
    def fail_parse(*args, **kwargs):
        raise AppError("PARSE_FAILED", "模拟解析失败")

    monkeypatch.setattr("app.services.pipeline.DocumentParser.parse", fail_parse)
    contract = upload_docx(authorized)
    response = authorized.post(f"/api/v1/contracts/{contract['id']}/review")
    assert response.status_code == 202
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        state = authorized.get(
            f"/api/v1/contracts/{contract['id']}/review-status"
        ).json()
        if state["task"]["status"] == "FAILED":
            break
        time.sleep(0.02)
    assert state["task"]["status"] == "FAILED"
    assert state["task"]["result_snapshot"]["stage_results"]["PARSE"]["status"] == "FAILED"


def test_structured_log_metadata_excludes_contract_content():
    record = logging.LogRecord("scr", logging.INFO, "", 0, "llm_call", (), None)
    record.prompt_name = "risk_analysis"
    record.prompt_version = "v2-performance"
    record.input_chars = 1234
    record.max_tokens = 2200
    record.max_completion_tokens = 3200
    record.enable_thinking = True
    record.thinking_budget = 1000
    record.reasoning_tokens = 800
    record.final_output_tokens = 500
    record.batch_index = 1
    record.batch_count = 3
    record.retry_count = 0
    record.contract_content = "不得进入日志的合同原文"
    output = json.loads(JsonFormatter().format(record))
    assert output["input_chars"] == 1234 and output["max_tokens"] == 2200
    assert output["max_completion_tokens"] == 3200 and output["enable_thinking"] is True
    assert output["reasoning_tokens"] == 800 and output["final_output_tokens"] == 500
    assert output["batch_index"] == 1 and output["batch_count"] == 3
    assert "合同原文" not in json.dumps(output, ensure_ascii=False)

