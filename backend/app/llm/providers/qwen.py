from app.core.config import Settings
from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class QwenLLMProvider(OpenAICompatibleProvider):
    def __init__(self, settings: Settings, *, vision: bool = False):
        super().__init__(
            settings,
            "qwen",
            settings.qwen_base_url,
            settings.qwen_api_key,
            settings.qwen_vision_model if vision else settings.qwen_model,
            vision or settings.llm_supports_vision,
        )
        self.capabilities.supports_thinking = True
        self.capabilities.uses_max_completion_tokens = True
