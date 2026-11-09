import base64
import hashlib
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import TypeVar, cast

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.llm.base import BaseLLMProvider
from app.llm.factory import LLMFactory
from app.llm.parsers.structured import StructuredOutputParser
from app.llm.prompts import GUARD, PROMPTS, prompt_version
from app.llm.providers.mock import MockLLMProvider
from app.models import LLMCallLog, PromptVersion, ReviewTask

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger("scr")


@dataclass
class LLMCallRequest:
    name: str
    payload: dict
    schema: type[BaseModel]
    max_tokens: int | None = None
    max_completion_tokens: int | None = None
    enable_thinking: bool | None = None
    thinking_budget: int | None = None
    batch_index: int | None = None
    batch_count: int | None = None
    messages: list[dict] | None = field(default=None, repr=False)


@dataclass
class _AttemptRecord:
    name: str
    provider: str
    model: str
    duration: float
    usage: dict
    status: str
    error_code: str | None
    input_hash: str
    input_chars: int
    max_tokens: int
    max_completion_tokens: int | None
    enable_thinking: bool | None
    thinking_budget: int | None
    batch_index: int | None
    batch_count: int | None
    retry_count: int
    log_id: int | None = None


@dataclass
class LLMCallOutcome:
    request: LLMCallRequest
    result: BaseModel | None = None
    error: AppError | None = None
    records: list[_AttemptRecord] = field(default_factory=list)
    warning: str | None = None
    call_id: int | None = None
    provider: str = ""
    model: str = ""


class _AttemptFailed(Exception):
    def __init__(self, error: AppError, record: _AttemptRecord):
        self.error, self.record = error, record
        super().__init__(error.message)


class LLMService:
    def __init__(
        self,
        db: Session,
        contract_id: int | None = None,
        task_id: int | None = None,
        provider: BaseLLMProvider | None = None,
    ):
        self.db, self.contract_id, self.task_id = db, contract_id, task_id
        task = db.get(ReviewTask, task_id) if task_id and provider is None else None
        self.provider = provider or (
            LLMFactory.create(LLMFactory.configuration(task.provider, task.model))
            if task else LLMFactory.create()
        )
        self.last_call_id: int | None = None
        self.last_provider = self.provider.name
        self.last_model = self.provider.model
        self.warnings: list[str] = []

    def vision_call(self, image_path, finding_type: str):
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
        request = LLMCallRequest(
            "visual_compliance",
            {"finding_type": finding_type, "image_sha256": hashlib.sha256(encoded.encode()).hexdigest()},
            VisualConfirmation,
            messages=messages,
        )
        outcome = self._execute_with_fallback(self._normalize(request), provider)
        self._persist_outcomes([outcome])
        return self._unwrap(outcome)

    def call(
        self,
        name: str,
        payload: dict,
        schema: type[T],
        *,
        max_tokens: int | None = None,
        batch_index: int | None = None,
        batch_count: int | None = None,
    ) -> T:
        outcomes = self.call_many(
            [
                LLMCallRequest(
                    name,
                    payload,
                    schema,
                    max_tokens=max_tokens,
                    batch_index=batch_index,
                    batch_count=batch_count,
                )
            ],
            max_workers=1,
        )
        return cast(T, self._unwrap(outcomes[0]))

    def call_many(
        self, requests: list[LLMCallRequest], *, max_workers: int
    ) -> list[LLMCallOutcome]:
        """Execute model work concurrently and persist every log on the caller thread."""
        normalized = [self._normalize(request, self.provider.name) for request in requests]
        if not normalized:
            return []
        workers = max(1, min(max_workers, len(normalized)))
        if workers == 1:
            outcomes = [self._execute_with_fallback(request, self.provider) for request in normalized]
        else:
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="llm") as executor:
                futures = [
                    executor.submit(self._execute_with_fallback, request, self.provider)
                    for request in normalized
                ]
                # Preserve request order even when calls finish out of order.
                outcomes = [future.result() for future in futures]
        self._persist_outcomes(outcomes)
        return outcomes

    @staticmethod
    def _unwrap(outcome: LLMCallOutcome) -> BaseModel:
        if outcome.error:
            raise outcome.error
        if outcome.result is None:
            raise AppError("LLM_ERROR", "模型未返回结构化结果")
        return outcome.result

    @staticmethod
    def _normalize(request: LLMCallRequest, provider: str | None = None) -> LLMCallRequest:
        if request.name not in PROMPTS:
            raise AppError("LLM_TASK_UNKNOWN", "未知模型任务")
        options = get_settings().generation_options_for(request.name, provider)
        for name, value in options.items():
            if getattr(request, name) is None:
                setattr(request, name, value)
        return request

    @staticmethod
    def _messages(request: LLMCallRequest) -> list[dict]:
        if request.messages is not None:
            return request.messages
        # Compact schema JSON reduces prompt tokens while preserving validation constraints.
        schema_json = json.dumps(
            request.schema.model_json_schema(), ensure_ascii=False, separators=(",", ":")
        )
        return [
            {
                "role": "system",
                "content": GUARD + "\n" + PROMPTS[request.name] + "\nJSON Schema:\n" + schema_json,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"task": request.name, "data": request.payload},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            },
        ]

    def _execute_with_fallback(
        self, request: LLMCallRequest, provider: BaseLLMProvider
    ) -> LLMCallOutcome:
        records: list[_AttemptRecord] = []
        try:
            result, record = self._execute_attempt(request, provider)
            return LLMCallOutcome(
                request=request,
                result=result,
                records=[record],
                provider=provider.name,
                model=provider.model,
            )
        except _AttemptFailed as failure:
            records.append(failure.record)
            primary_error = failure.error

        settings = get_settings()
        if settings.llm_allow_mock_fallback and provider.name != "mock":
            mock = MockLLMProvider(settings)
            warning = f"{request.name}: {primary_error.code}，已明确降级为 Mock 演示结果"
            try:
                result, record = self._execute_attempt(request, mock)
                return LLMCallOutcome(
                    request=request,
                    result=result,
                    records=records + [record],
                    warning=warning,
                    provider=mock.name,
                    model=mock.model,
                )
            except _AttemptFailed as failure:
                records.append(failure.record)
                primary_error = failure.error
        return LLMCallOutcome(request=request, error=primary_error, records=records)

    def _execute_attempt(
        self, request: LLMCallRequest, provider: BaseLLMProvider
    ) -> tuple[BaseModel, _AttemptRecord]:
        serialized = json.dumps(request.payload, ensure_ascii=False, separators=(",", ":"))
        messages = self._messages(request)
        started = time.perf_counter()
        usage: dict = {}
        retry_count = 0
        error: AppError | None = None
        try:
            response = provider.structured_chat(
                messages,
                request.schema,
                max_tokens=request.max_tokens,
                max_completion_tokens=request.max_completion_tokens,
                enable_thinking=request.enable_thinking,
                thinking_budget=request.thinking_budget,
            )
            usage = dict(response.usage)
            retry_count += response.retry_count
            try:
                result = StructuredOutputParser.parse(response.content, request.schema)
            except AppError:
                repair_instruction = "前次响应不满足 JSON Schema。请重新输出严格 JSON，保留证据，不得新增猜测。"
                if request.name == "contract_chat":
                    repair_instruction += (
                        "重点检查字符串内未转义的英文双引号。条款引文一律使用中文「」，"
                        "字符串内换行必须转义为\\n，不得直接换行。JSON 字段名仍使用英文双引号。"
                        "原条款逐字保留；不得更改用户要求的比例、期限和修改对象。"
                        "answer 简短说明，完整建议稿放 revision，不重复长文。"
                    )
                repair_messages = messages + [
                    {"role": "assistant", "content": response.content[:20000]},
                    {
                        "role": "user",
                        "content": repair_instruction,
                    },
                ]
                retry_count += 1
                repair = provider.structured_chat(
                    repair_messages,
                    request.schema,
                    max_tokens=request.max_tokens,
                    max_completion_tokens=request.max_completion_tokens,
                    enable_thinking=request.enable_thinking,
                    thinking_budget=request.thinking_budget,
                )
                combined_usage = {**usage, **repair.usage}
                for key in {
                    "prompt_tokens", "completion_tokens", "total_tokens",
                    "reasoning_tokens", "final_output_tokens",
                } & combined_usage.keys():
                    first, second = usage.get(key, 0), repair.usage.get(key, 0)
                    combined_usage[key] = (
                        first + second if isinstance(first, int) and isinstance(second, int) else None
                    )
                usage = combined_usage
                retry_count += repair.retry_count
                result = StructuredOutputParser.parse(repair.content, request.schema)
            record = self._record(
                request, provider, serialized, started, usage, "SUCCESS", None, retry_count
            )
            return result, record
        except AppError as exc:
            error = exc
            if isinstance(exc.detail, dict):
                retry_count += int(exc.detail.get("retry_count", 0))
                error_usage = exc.detail.get("usage")
                if isinstance(error_usage, dict):
                    usage = error_usage
        except Exception as exc:
            error = AppError("LLM_ERROR", f"模型调用失败 ({type(exc).__name__})")
        record = self._record(
            request,
            provider,
            serialized,
            started,
            usage,
            "FAILED",
            error.code,
            retry_count,
        )
        raise _AttemptFailed(error, record)

    @staticmethod
    def _record(
        request: LLMCallRequest,
        provider: BaseLLMProvider,
        serialized: str,
        started: float,
        usage: dict,
        status: str,
        error_code: str | None,
        retry_count: int,
    ) -> _AttemptRecord:
        return _AttemptRecord(
            name=request.name,
            provider=provider.name,
            model=provider.model,
            duration=round(time.perf_counter() - started, 4),
            usage=usage,
            status=status,
            error_code=error_code,
            input_hash=hashlib.sha256(serialized.encode()).hexdigest(),
            input_chars=len(serialized),
            max_tokens=request.max_tokens or get_settings().llm_max_tokens,
            max_completion_tokens=(
                request.max_completion_tokens
                if provider.capabilities.uses_max_completion_tokens
                else None
            ),
            enable_thinking=(
                request.enable_thinking if provider.capabilities.supports_thinking else None
            ),
            thinking_budget=(
                request.thinking_budget
                if provider.capabilities.supports_thinking and request.enable_thinking
                else None
            ),
            batch_index=request.batch_index,
            batch_count=request.batch_count,
            retry_count=retry_count,
        )

    def _persist_outcomes(self, outcomes: list[LLMCallOutcome]) -> None:
        prompt_ids: dict[str, int | None] = {}
        pairs: list[tuple[_AttemptRecord, LLMCallLog]] = []
        for outcome in outcomes:
            for record in outcome.records:
                if record.name not in prompt_ids:
                    prompt_ids[record.name] = self.db.scalar(
                        select(PromptVersion.id).where(
                            PromptVersion.prompt_name == record.name,
                            PromptVersion.prompt_version == prompt_version(record.name),
                        )
                    )
                usage = {
                    **record.usage,
                    "input_chars": record.input_chars,
                    "max_tokens": record.max_tokens,
                    "max_completion_tokens": record.max_completion_tokens,
                    "enable_thinking": record.enable_thinking,
                    "thinking_budget": record.thinking_budget,
                    "reasoning_tokens": record.usage.get("reasoning_tokens"),
                    "final_output_tokens": record.usage.get("final_output_tokens"),
                    "batch_index": record.batch_index,
                    "batch_count": record.batch_count,
                    "retry_count": record.retry_count,
                }
                log = LLMCallLog(
                    contract_id=self.contract_id,
                    task_id=self.task_id,
                    prompt_version_id=prompt_ids[record.name],
                    provider=record.provider,
                    model=record.model,
                    prompt_name=record.name,
                    prompt_version=prompt_version(record.name),
                    duration=record.duration,
                    token_usage=usage,
                    status=record.status,
                    error_code=record.error_code,
                    input_hash=record.input_hash,
                )
                self.db.add(log)
                pairs.append((record, log))
        self.db.flush()
        for record, log in pairs:
            record.log_id = log.id
            logger.info(
                "llm_call",
                extra={
                    "contract_id": self.contract_id,
                    "task_id": self.task_id,
                    "stage": record.name,
                    "prompt_name": record.name,
                    "prompt_version": prompt_version(record.name),
                    "provider": record.provider,
                    "model": record.model,
                    "duration": record.duration,
                    "token_usage": record.usage,
                    "input_chars": record.input_chars,
                    "max_tokens": record.max_tokens,
                    "max_completion_tokens": record.max_completion_tokens,
                    "enable_thinking": record.enable_thinking,
                    "thinking_budget": record.thinking_budget,
                    "reasoning_tokens": record.usage.get("reasoning_tokens"),
                    "final_output_tokens": record.usage.get("final_output_tokens"),
                    "batch_index": record.batch_index,
                    "batch_count": record.batch_count,
                    "retry_count": record.retry_count,
                    "error_code": record.error_code,
                },
            )
        self.db.commit()
        for outcome in outcomes:
            successful = next(
                (record for record in reversed(outcome.records) if record.status == "SUCCESS"), None
            )
            selected = successful or (outcome.records[-1] if outcome.records else None)
            if selected:
                outcome.call_id = selected.log_id
                outcome.provider, outcome.model = selected.provider, selected.model
            if outcome.warning:
                self.warnings.append(outcome.warning)
        last = next((outcome for outcome in reversed(outcomes) if outcome.records), None)
        if last:
            self.last_call_id = last.call_id
            self.last_provider, self.last_model = last.provider, last.model

