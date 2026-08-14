from functools import lru_cache

from app.config import get_settings
from app.llm.base import ContractLlmProvider
from app.llm.errors import LlmServiceError
from app.llm.qwen_provider import QwenApiProvider


class LlmProviderFactory:
    @staticmethod
    def create() -> ContractLlmProvider:
        settings = get_settings()
        if settings.competition_model_route != "QWEN_API_ONLY" or settings.llm_provider != "qwen_api":
            raise LlmServiceError("LLM_PROVIDER_INVALID", "Competition model route must use qwen_api", 500)
        return QwenApiProvider(settings)


@lru_cache
def get_llm_provider() -> ContractLlmProvider:
    return LlmProviderFactory.create()
