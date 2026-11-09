from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.core.errors import AppError


class ModelCapabilities(BaseModel):
    supports_json: bool = True
    supports_vision: bool = False
    supports_streaming: bool = False
    supports_thinking: bool = False
    uses_max_completion_tokens: bool = False
    context_length: int = 32768


@dataclass
class LLMResponse:
    content: str
    usage: dict = field(default_factory=dict)
    retry_count: int = 0


class BaseLLMProvider(ABC):
    name: str
    model: str
    capabilities: ModelCapabilities

    @abstractmethod
    def chat(self, messages: list[dict], *, json_mode: bool = False) -> LLMResponse:
        """Generate a response without coupling the caller to an SDK."""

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
        # The default keeps third-party/test providers backward compatible. Providers that
        # support request-specific budgets override this method.
        return self.chat(messages, json_mode=self.capabilities.supports_json)

    @abstractmethod
    def health_check(self) -> dict:
        """A bounded readiness check, without exposing secrets."""

    def get_model_info(self) -> dict:
        return {
            "provider": self.name,
            "model": self.model,
            "capabilities": self.capabilities.model_dump(),
            "mock": self.name == "mock",
        }

    def vision_chat(self, messages: list[dict]) -> LLMResponse:
        if not self.capabilities.supports_vision:
            raise AppError("VISION_FAILED", "当前模型未声明视觉能力")
        return self.chat(messages, json_mode=self.capabilities.supports_json)
