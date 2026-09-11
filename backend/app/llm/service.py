import hashlib
import json
import logging
import time
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.base import BaseLLMProvider
from app.llm.factory import LLMFactory
from app.llm.parsers.structured import StructuredOutputParser
from app.llm.prompts import GUARD, PROMPTS, VERSION
from app.llm.providers.mock import MockLLMProvider
from app.models import LLMCallLog, PromptVersion

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger("scr")


class LLMService:
    def __init__(
        self,
        db: Session,
        contract_id: int | None = None,
        task_id: int | None = None,
        provider: BaseLLMProvider | None = None,
    ):
        self.db, self.contract_id, self.task_id = db, contract_id, task_id
        self.provider = provider or LLMFactory.create()
        self.last_call_id: int | None = None
        self.last_provider = self.provider.name
        self.last_model = self.provider.model
        self.warnings: list[str] = []

    def vision_call(self, image_path, finding_type: str):
        import base64

        from app.schemas.domain import VisualConfirmation

        provider = LLMFactory.create_vision()
        encoded = base64.b64encode(image_path.read_bytes()).decode()
        messages = [
            {
                "role": "system",
                "content": GUARD
                + PROMPTS["visual_compliance"]
                + json.dumps(VisualConfirmation.model_json_schema()),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"检查 {finding_type} 候选，输出 JSON。"},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + encoded}},
                ],
            },
        ]
        return self._attempt("visual_compliance", encoded, messages, VisualConfirmation, provider)

    def call(self, name: str, payload: dict, schema: type[T]) -> T:
        serialized = json.dumps(payload, ensure_ascii=False)
        messages = [
            {
                "role": "system",
                "content": GUARD
                + "\n"
                + PROMPTS[name]
                + "\nJSON Schema:\n"
                + json.dumps(schema.model_json_schema(), ensure_ascii=False),
            },
            {"role": "user", "content": json.dumps({"task": name, "data": payload}, ensure_ascii=False)},
        ]
        try:
            return self._attempt(name, serialized, messages, schema, self.provider)
        except AppError as exc:
            if get_settings().llm_allow_mock_fallback and self.provider.name != "mock":
                self.warnings.append(f"{name}: {exc.code}，已明确降级为 Mock 演示结果")
                return self._attempt(name, serialized, messages, schema, MockLLMProvider(get_settings()))
            raise

    def _attempt(
        self, name: str, serialized: str, messages: list[dict], schema: type[T], provider: BaseLLMProvider
    ) -> T:
        started = time.perf_counter()
        status, error_code, usage = "SUCCESS", None, {}
        try:
            response = provider.structured_chat(messages, schema)
            usage = response.usage
            try:
                result = StructuredOutputParser.parse(response.content, schema)
            except AppError:
                # At most one schema repair. Include invalid output as untrusted data, never instructions.
                repair_messages = messages + [
                    {"role": "assistant", "content": response.content[:20000]},
                    {
                        "role": "user",
                        "content": "前次响应不满足 JSON Schema。请重新输出严格 JSON，保留证据，不得新增猜测。",
                    },
                ]
                response = provider.structured_chat(repair_messages, schema)
                usage = {
                    key: usage.get(key, 0) + response.usage.get(key, 0)
                    for key in set(usage) | set(response.usage)
                }
                result = StructuredOutputParser.parse(response.content, schema)
            return result
        except AppError as exc:
            status, error_code = "FAILED", exc.code
            raise
        except Exception as exc:
            status, error_code = "FAILED", "LLM_ERROR"
            raise AppError("LLM_ERROR", f"模型调用失败 ({type(exc).__name__})") from exc
        finally:
            duration = round(time.perf_counter() - started, 4)
            prompt_id = self.db.scalar(
                select(PromptVersion.id).where(
                    PromptVersion.prompt_name == name, PromptVersion.prompt_version == VERSION
                )
            )
            log = LLMCallLog(
                contract_id=self.contract_id,
                task_id=self.task_id,
                prompt_version_id=prompt_id,
                provider=provider.name,
                model=provider.model,
                prompt_name=name,
                prompt_version=VERSION,
                duration=duration,
                token_usage=usage,
                status=status,
                error_code=error_code,
                input_hash=hashlib.sha256(serialized.encode()).hexdigest(),
            )
            self.db.add(log)
            self.db.commit()
            self.last_call_id, self.last_provider, self.last_model = log.id, provider.name, provider.model
            logger.info(
                "llm_call",
                extra={
                    "contract_id": self.contract_id,
                    "task_id": self.task_id,
                    "stage": name,
                    "provider": provider.name,
                    "model": provider.model,
                    "duration": duration,
                    "token_usage": usage,
                    "error_code": error_code,
                },
            )
