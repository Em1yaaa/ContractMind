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
            vision or settings.llm_supports_vision,
        )
