from app.core.config import Settings, get_settings
from app.llm.base import BaseLLMProvider
from app.llm.providers.local import LocalLLMProvider
from app.llm.providers.mock import MockLLMProvider
from app.llm.providers.qwen import QwenLLMProvider


class LLMFactory:
    @staticmethod
    def configuration(provider: str, model: str | None = None) -> Settings:
        """Copy a profile; never mutate the process-wide configuration or credentials."""
        if provider not in {"mock", "qwen", "local"}:
            from app.core.errors import AppError

            raise AppError("LLM_PROVIDER_INVALID", "未知审核模型", 400)
        updates = {"llm_provider": provider}
        if model is not None and provider in {"qwen", "local"}:
            updates["qwen_model" if provider == "qwen" else "local_llm_model"] = model
        return get_settings().model_copy(update=updates)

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
