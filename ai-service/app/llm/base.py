from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from app.llm.schemas import ModelInvocationMetadata

T = TypeVar("T", bound=BaseModel)


class ContractLlmProvider(Protocol):
    async def invoke(
        self,
        prompt_name: str,
        payload: dict[str, Any],
        response_type: type[T],
    ) -> tuple[T, ModelInvocationMetadata]: ...
