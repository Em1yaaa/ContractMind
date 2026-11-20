import time

import httpx
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import AppError
from app.llm.base import BaseLLMProvider, LLMResponse, ModelCapabilities


class OpenAICompatibleProvider(BaseLLMProvider):
    def __init__(
        self, settings: Settings, name: str, base_url: str, api_key: str, model: str, vision: bool = False
    ):
        self.settings, self.name, self.base_url, self.api_key, self.model = (
            settings,
            name,
            base_url.rstrip("/"),
            api_key,
            model,
        )
        self.capabilities = ModelCapabilities(
            supports_json=settings.llm_supports_json,
            supports_vision=vision,
            supports_streaming=True,
            context_length=settings.llm_context_length,
        )
        self.temperature = settings.llm_temperature

    def configured(self) -> bool:
        return bool(self.model and self.base_url and (self.api_key or self.name == "local"))

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def generation_parameters(
        self, max_tokens, max_completion_tokens, enable_thinking, thinking_budget
    ) -> dict:
        parameters = {}
        if self.capabilities.uses_max_completion_tokens:
            parameters["max_completion_tokens"] = (
                max_completion_tokens or max_tokens or self.settings.llm_max_tokens
            )
        else:
            parameters["max_tokens"] = max_tokens or self.settings.llm_max_tokens
        if self.capabilities.supports_thinking and enable_thinking is not None:
            parameters["enable_thinking"] = enable_thinking
            if enable_thinking and thinking_budget is not None:
                parameters["thinking_budget"] = thinking_budget
        return parameters

    def chat(
        self,
        messages: list[dict],
        *,
        json_mode: bool = False,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
        enable_thinking: bool | None = None,
        thinking_budget: int | None = None,
    ) -> LLMResponse:
        if not self.configured():
            raise AppError(
                "LLM_NOT_CONFIGURED", f"请配置 {self.name.upper()} 的模型名称、Base URL 及所需 API Key"
            )
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "stream": False,
        }
        body.update(self.generation_parameters(
            max_tokens, max_completion_tokens, enable_thinking, thinking_budget
        ))
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        last_error = AppError("LLM_ERROR", "模型请求失败")
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                with httpx.Client(timeout=self.settings.llm_timeout, follow_redirects=False) as client:
                    response = client.post(
                        self.base_url + "/chat/completions", headers=self.headers(), json=body
                    )
                if response.status_code in (429, 500, 502, 503, 504):
                    last_error = AppError(
                        "LLM_RATE_LIMIT" if response.status_code == 429 else "LLM_HTTP_ERROR",
                        f"模型服务暂不可用 (HTTP {response.status_code})",
                        detail={"retry_count": attempt},
                    )
                    if attempt < self.settings.llm_max_retries:
                        time.sleep(min(4, 0.5 * 2**attempt))
                        continue
                    raise last_error
                if response.status_code >= 400:
                    raise AppError(
                        "LLM_HTTP_ERROR",
                        f"模型接口拒绝请求 (HTTP {response.status_code})；请检查配置与能力声明",
                    )
                try:
                    data = response.json()
                    choice = data["choices"][0]
                    usage = self._usage(data)
                    usage["request_max_tokens"] = body.get("max_tokens")
                    usage["request_max_completion_tokens"] = body.get("max_completion_tokens")
                    if choice.get("finish_reason") == "length":
                        raise AppError(
                            "LLM_TRUNCATED",
                            "模型输出被截断，请调大输出上限或减小分块",
                            detail={"retry_count": attempt, "usage": usage},
                        )
                    message = choice["message"]
                    if message.get("refusal"):
                        raise AppError("LLM_REFUSAL", "模型拒绝生成本次内容")
                    content = message.get("content")
                    if not isinstance(content, str) or not content.strip():
                        reasoning_only = bool(message.get("reasoning") or message.get("reasoning_content"))
                        raise AppError(
                            "LLM_EMPTY",
                            "模型仅返回推理过程，未生成最终答案；请检查输出预算和推理配置"
                            if reasoning_only else "模型返回空内容",
                            detail={"retry_count": attempt, "usage": usage},
                        )
                    return LLMResponse(content, usage, retry_count=attempt)
                except (ValueError, KeyError, IndexError, TypeError) as exc:
                    raise AppError("LLM_INVALID_JSON", "模型接口响应格式异常") from exc
            except httpx.TimeoutException:
                last_error = AppError(
                    "LLM_TIMEOUT", "大模型请求超时", detail={"retry_count": attempt}
                )
            except httpx.RequestError:
                last_error = AppError(
                    "LLM_CONNECTION_FAILED", "无法连接大模型服务", detail={"retry_count": attempt}
                )
            if attempt < self.settings.llm_max_retries:
                time.sleep(min(4, 0.5 * 2**attempt))
        raise last_error

    def structured_chat(
        self,
        messages: list[dict],
        schema: type[BaseModel],
        *,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
        enable_thinking: bool | None = None,
        thinking_budget: int | None = None,
    ) -> LLMResponse:
        return self.chat(
            messages,
            json_mode=self.capabilities.supports_json,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            enable_thinking=enable_thinking,
            thinking_budget=thinking_budget,
        )

    @staticmethod
    def _usage(data: dict) -> dict:
        raw = data.get("usage", {}) if isinstance(data, dict) else {}
        usage = {
            key: value
            for key, value in raw.items()
            if key in {"prompt_tokens", "completion_tokens", "total_tokens"}
            and isinstance(value, int)
        }
        details = raw.get("completion_tokens_details")
        reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
        reasoning = reasoning if isinstance(reasoning, int) else None
        completion = usage.get("completion_tokens")
        usage["reasoning_tokens"] = reasoning
        usage["final_output_tokens"] = (
            max(0, completion - reasoning)
            if isinstance(completion, int) and reasoning is not None
            else None
        )
        return usage

    def health_check(self) -> dict:
        if not self.configured():
            return {
                "status": "NOT_CONFIGURED",
                **self.get_model_info(),
                "detail": "请在 .env 配置模型名称和连接参数",
            }
        try:
            with httpx.Client(timeout=min(5, self.settings.llm_timeout)) as client:
                response = client.get(self.base_url + "/models", headers=self.headers())
            return {
                "status": "CONNECTED" if response.is_success else "ERROR",
                **self.get_model_info(),
                "detail": "模型列表接口检查；生成能力请点击测试"
                if response.is_success
                else f"HTTP {response.status_code}",
            }
        except httpx.RequestError:
            return {"status": "ERROR", **self.get_model_info(), "detail": "连接失败或超时"}
