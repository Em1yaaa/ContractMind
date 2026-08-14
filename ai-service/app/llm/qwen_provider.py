import asyncio
import json
import logging
import time
from typing import Any, TypeVar
from uuid import uuid4

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.llm.errors import LlmServiceError
from app.llm.json_repair import parse_json_with_limited_repair
from app.llm.prompt_registry import get_prompt
from app.llm.schemas import ModelInvocationMetadata

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class QwenApiProvider:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def invoke(self, prompt_name: str, payload: dict[str, Any], response_type: type[T]) -> tuple[T, ModelInvocationMetadata]:
        if not self.settings.qwen_api_key.strip():
            raise LlmServiceError("LLM_NOT_CONFIGURED", "Qwen API key is not configured", 503)
        prompt = get_prompt(prompt_name)
        request_id = str(uuid4())
        response_schema = response_type.model_json_schema()
        body = {
            "model": self.settings.qwen_model,
            "messages": [
                {"role": "system", "content": prompt.system},
                {
                    "role": "user",
                    "content": (
                        f"{prompt.instruction}\n"
                        "必须只返回一个符合下列 JSON Schema 的 JSON 对象，不要输出 Markdown、解释或额外字段。\n"
                        f"JSON Schema：{json.dumps(response_schema, ensure_ascii=False, separators=(',', ':'))}\n"
                        f"输入 JSON：{json.dumps(payload, ensure_ascii=False)}"
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }
        started = time.perf_counter()
        response = await self._post_with_retry(body, request_id)
        latency_ms = int((time.perf_counter() - started) * 1000)
        try:
            raw = response.json()
            content = raw["choices"][0]["message"]["content"]
            parsed = parse_json_with_limited_repair(content, self.settings.llm_json_repair_attempts)
            result = response_type.model_validate(parsed, strict=True)
            usage = raw.get("usage", {})
        except (KeyError, IndexError, TypeError, ValueError, ValidationError, json.JSONDecodeError) as exc:
            logger.warning(
                "Qwen structured response validation failed requestId=%s responseType=%s errorType=%s",
                request_id,
                response_type.__name__,
                type(exc).__name__,
            )
            raise LlmServiceError("QWEN_INVALID_JSON", "Qwen returned an invalid structured result", 502, True) from exc
        metadata = ModelInvocationMetadata(
            modelName="Qwen", modelVersion=self.settings.qwen_model,
            promptVersion=prompt.version, latencyMs=latency_ms,
            inputTokenCount=int(usage.get("prompt_tokens", 0)),
            outputTokenCount=int(usage.get("completion_tokens", 0)),
            requestId=raw.get("id", request_id),
        )
        logger.info("Qwen invocation succeeded requestId=%s promptVersion=%s latencyMs=%s", metadata.requestId, prompt.version, latency_ms)
        return result, metadata

    async def _post_with_retry(self, body: dict[str, Any], request_id: str) -> httpx.Response:
        attempts = max(0, self.settings.qwen_max_retries) + 1
        for attempt in range(attempts):
            try:
                async with httpx.AsyncClient(timeout=self.settings.qwen_timeout_seconds, transport=self.transport) as client:
                    response = await client.post(
                        f"{self.settings.qwen_api_base_url.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {self.settings.qwen_api_key}", "X-Request-Id": request_id},
                        json=body,
                    )
                if response.status_code in (401, 403):
                    raise LlmServiceError("LLM_AUTHENTICATION_FAILED", "Qwen authentication failed", 502)
                if response.status_code == 429:
                    if attempt + 1 < attempts:
                        await asyncio.sleep(0.1 * (attempt + 1))
                        continue
                    raise LlmServiceError("LLM_RATE_LIMITED", "Qwen request was rate limited", 503, True)
                if response.status_code >= 500:
                    if attempt + 1 < attempts:
                        await asyncio.sleep(0.1 * (attempt + 1))
                        continue
                    raise LlmServiceError("LLM_SERVICE_UNAVAILABLE", "Qwen upstream service failed", 503, True)
                response.raise_for_status()
                return response
            except httpx.TimeoutException as exc:
                if attempt + 1 >= attempts:
                    raise LlmServiceError("LLM_TIMEOUT", "Qwen request timed out", 504, True) from exc
            except httpx.NetworkError as exc:
                if attempt + 1 >= attempts:
                    raise LlmServiceError("LLM_SERVICE_UNAVAILABLE", "Qwen network request failed", 503, True) from exc
        raise LlmServiceError("LLM_SERVICE_UNAVAILABLE", "Qwen service failed", 503, True)
