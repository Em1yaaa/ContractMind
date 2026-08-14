from typing import Any

from fastapi.testclient import TestClient

from app.llm.provider_factory import get_llm_provider
from app.llm.schemas import (
    ChatAdviceResult, ClassificationResult, ExtractionResult, GraphExtractionResult,
    ModelInvocationMetadata, RiskAuditResult,
)
from app.main import app, compact_payload


class FakeProvider:
    async def invoke(self, prompt_name: str, payload: dict[str, Any], response_type: type):
        values = {
            ClassificationResult: {
                "typeCode": "NDA", "typeName": "保密协议", "confidence": 0.95,
                "reasoningSummary": "matched", "evidence": [evidence()],
            },
            ExtractionResult: {"fields": [
                {"fieldCode": code, "fieldName": code, "rawValue": "未知",
                 "normalizedValue": "", "confidence": 0.2, "evidence": []}
                for code in ("PARTY_A", "PARTY_B", "SIGNING_DATE", "CONTRACT_AMOUNT", "PERFORMANCE_TERM", "DISPUTE_RESOLUTION")
            ]},
            RiskAuditResult: {"risks": [], "clauseComparisons": [], "auditSummary": "未发现明确风险"},
            GraphExtractionResult: {"nodes": [], "edges": []},
            ChatAdviceResult: {"answerSummary": "建议", "revisions": [{
                "affectedClause": "违约责任", "beforeText": "原文", "suggestedText": "建议文本",
                "reason": "控制风险", "relatedImpact": "责任上限", "paragraphId": "P-1",
                "pageNumber": 1, "riskWarning": "需法务确认",
            }]},
        }
        return response_type.model_validate(values[response_type], strict=True), ModelInvocationMetadata(
            modelName="Qwen", modelVersion="qwen-test", promptVersion=f"{prompt_name}-v1",
            latencyMs=10, inputTokenCount=1, outputTokenCount=1, requestId="mock-1",
        )


def evidence() -> dict:
    return {"paragraphId": "P-1", "pageNumber": 1, "excerpt": "保密条款"}


def paragraph() -> dict:
    return {"paragraphId": "P-1", "paragraphIndex": 0, "pageNumber": 1, "text": "保密条款"}


def test_all_model_endpoints_use_provider_without_real_network() -> None:
    app.dependency_overrides[get_llm_provider] = lambda: FakeProvider()
    client = TestClient(app)
    cases = [
        ("/ai/classify", {"contractId": 1, "title": "保密协议", "paragraphs": [paragraph()],
                          "allowedTypes": ["PURCHASE", "SALES", "NDA", "OUTSOURCING", "EMPLOYMENT"]}),
        ("/ai/extract", {"contractId": 1, "contractType": "NDA", "paragraphs": [paragraph()]}),
        ("/ai/risk-audit", {"contractId": 1, "contractType": "NDA", "paragraphs": [paragraph()], "standardClauses": []}),
        ("/ai/graph-extract", {"contractId": 1, "paragraphs": [paragraph()], "extractedFields": [], "risks": []}),
        ("/ai/chat-advice", {"contractId": 1, "question": "修改违约责任", "history": [],
                             "paragraphs": [paragraph()], "risks": []}),
    ]
    try:
        for path, payload in cases:
            response = client.post(path, json=payload)
            assert response.status_code == 200, response.text
            assert response.json()["metadata"]["modelName"] == "Qwen"
    finally:
        app.dependency_overrides.clear()


def test_extra_fields_are_rejected() -> None:
    response = TestClient(app).post("/ai/classify", json={
        "contractId": 1, "title": "合同", "paragraphs": [paragraph()],
        "allowedTypes": ["PURCHASE", "SALES", "NDA", "OUTSOURCING", "EMPLOYMENT"],
        "unexpected": True,
    })
    assert response.status_code == 422


def test_long_payload_keeps_head_keyword_and_tail_paragraphs() -> None:
    paragraphs = [
        {"paragraphId": f"P-{index}", "paragraphIndex": index, "text": "普通条款"}
        for index in range(120)
    ]
    paragraphs[80]["text"] = "仲裁条款"
    compact = compact_payload({"contractId": 1, "paragraphs": paragraphs})
    identifiers = {item["paragraphId"] for item in compact["paragraphs"]}
    assert {"P-0", "P-80", "P-119"}.issubset(identifiers)
