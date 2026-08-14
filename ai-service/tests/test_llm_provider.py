import json

import httpx
import pytest

from app.config import Settings
from app.llm.errors import LlmServiceError
from app.llm.qwen_provider import QwenApiProvider
from app.llm.schemas import ClassificationResult


def settings(**overrides) -> Settings:
    values = {
        "qwen_api_key": "test-key",
        "qwen_api_base_url": "https://example.test/v1",
        "qwen_model": "qwen-test",
        "qwen_max_retries": 1,
    }
    values.update(overrides)
    return Settings(**values)


def qwen_response(content: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "req-1",
            "choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        },
    )


@pytest.mark.anyio
async def test_qwen_provider_validates_strict_json_and_records_metadata() -> None:
    captured_request: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_request.update(json.loads(request.content))
        return qwen_response({
            "typeCode": "NDA", "typeName": "保密协议", "confidence": 0.95,
            "reasoningSummary": "存在保密义务", "evidence": [
                {"paragraphId": "P-1", "pageNumber": 1, "excerpt": "保密信息"}
            ],
        })

    transport = httpx.MockTransport(handler)
    result, metadata = await QwenApiProvider(settings(), transport).invoke(
        "classification", {"contractId": 1}, ClassificationResult
    )
    assert result.typeCode == "NDA"
    assert metadata.modelName == "Qwen"
    assert metadata.promptVersion == "classification-v1"
    assert metadata.inputTokenCount == 12
    user_prompt = captured_request["messages"][1]["content"]
    assert "JSON Schema" in user_prompt
    assert '"typeCode"' in user_prompt
    assert "不要输出 Markdown、解释或额外字段" in user_prompt


@pytest.mark.anyio
async def test_missing_key_has_explicit_auth_error() -> None:
    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(qwen_api_key="")).invoke(
            "classification", {}, ClassificationResult
        )
    assert captured.value.code == "LLM_NOT_CONFIGURED"


@pytest.mark.anyio
async def test_rate_limit_is_retried_then_reported() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429)

    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(), httpx.MockTransport(handler)).invoke(
            "classification", {}, ClassificationResult
        )
    assert captured.value.code == "LLM_RATE_LIMITED"
    assert calls == 2


@pytest.mark.anyio
async def test_unknown_enum_is_rejected() -> None:
    transport = httpx.MockTransport(lambda request: qwen_response({
        "typeCode": "UNKNOWN", "typeName": "未知", "confidence": 0.9,
        "reasoningSummary": "invalid", "evidence": [
            {"paragraphId": "P-1", "pageNumber": 1, "excerpt": "text"}
        ],
    }))
    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(), transport).invoke(
            "classification", {}, ClassificationResult
        )
    assert captured.value.code == "QWEN_INVALID_JSON"


@pytest.mark.anyio
async def test_timeout_has_explicit_error_code() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(), httpx.MockTransport(handler)).invoke(
            "classification", {}, ClassificationResult
        )
    assert captured.value.code == "LLM_TIMEOUT"


@pytest.mark.anyio
async def test_authentication_failure_is_explicit_and_not_retryable() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(401))
    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(), transport).invoke("classification", {}, ClassificationResult)
    assert captured.value.code == "LLM_AUTHENTICATION_FAILED"
    assert captured.value.retryable is False


@pytest.mark.anyio
async def test_upstream_5xx_is_service_unavailable() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(503))
    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(), transport).invoke("classification", {}, ClassificationResult)
    assert captured.value.code == "LLM_SERVICE_UNAVAILABLE"
    assert captured.value.retryable is True


@pytest.mark.anyio
async def test_network_failure_is_service_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable", request=request)

    with pytest.raises(LlmServiceError) as captured:
        await QwenApiProvider(settings(), httpx.MockTransport(handler)).invoke(
            "classification", {}, ClassificationResult
        )
    assert captured.value.code == "LLM_SERVICE_UNAVAILABLE"
    assert captured.value.retryable is True
