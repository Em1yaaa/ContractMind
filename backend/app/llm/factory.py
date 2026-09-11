from app.core.config import Settings, get_settings
from app.llm.base import BaseLLMProvider
from app.llm.providers.local import LocalLLMProvider
from app.llm.providers.mock import MockLLMProvider
from app.llm.providers.qwen import QwenLLMProvider


class LLMFactory:
    @staticmethod
    def create(settings: Settings | None = None) -> BaseLLMProvider:
        config = settings or get_settings()
        return {"mock": MockLLMProvider, "qwen": QwenLLMProvider, "local": LocalLLMProvider}[
            config.llm_provider
        ](config)

    @staticmethod
    def create_vision() -> BaseLLMProvider:
        from app.core.errors import AppError

        config = get_settings()
        if config.vision_provider == "none":
            raise AppError("VISION_FAILED", "视觉模型已禁用；CV 候选检测仍可使用")
        return {"qwen": QwenLLMProvider, "local": LocalLLMProvider}[config.vision_provider](
            config, vision=True
        )
