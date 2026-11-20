from app.core.config import Settings
from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class LocalLLMProvider(OpenAICompatibleProvider):
    def __init__(self, settings: Settings, *, vision: bool = False):
        super().__init__(
            settings,
            "local",
            settings.local_llm_base_url,
            settings.local_llm_api_key,
            settings.local_vision_model if vision else settings.local_llm_model,
            vision or settings.local_llm_supports_vision or settings.llm_supports_vision,
        )
        self.capabilities.supports_thinking = settings.local_llm_supports_thinking
        # 自托管 vLLM 的 generation_config 默认 temperature=1.0；按服务方建议使用
        # 0.6–0.7，避免思考段发散。云端 Provider 继续使用 LLM_TEMPERATURE。
        self.temperature = settings.local_llm_temperature
        # JSON-in-text is still schema-validated by LLMService. Constrained
        # generation must be explicitly enabled for this server's capabilities.
        self.capabilities.supports_json = settings.local_llm_supports_json
        self.capabilities.context_length = settings.local_llm_context_length or settings.llm_context_length

    def generation_parameters(
        self, max_tokens, max_completion_tokens, enable_thinking, thinking_budget
    ) -> dict:
        # vLLM controls Qwen reasoning through its chat template, unlike DashScope.
        if not self.capabilities.supports_thinking:
            return super().generation_parameters(
                max_tokens, max_completion_tokens, enable_thinking, thinking_budget
            )
        return {
            "max_tokens": (max_completion_tokens if enable_thinking else max_tokens)
            or self.settings.llm_max_tokens,
            "chat_template_kwargs": {"enable_thinking": bool(enable_thinking)},
        }
