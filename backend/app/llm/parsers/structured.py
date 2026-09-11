import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.errors import AppError

T = TypeVar("T", bound=BaseModel)


class StructuredOutputParser:
    @staticmethod
    def parse(content: str, schema: type[T]) -> T:
        if not isinstance(content, str) or not content.strip():
            raise AppError("LLM_INVALID_JSON", "模型返回空内容")
        # raw_decode respects quoted braces and strips markdown/prose wrappers safely.
        decoder = json.JSONDecoder()
        for index, char in enumerate(content):
            if char != "{":
                continue
            try:
                obj, _end = decoder.raw_decode(content[index:])
                return schema.model_validate(obj)
            except (json.JSONDecodeError, ValidationError):
                continue
        raise AppError("LLM_INVALID_JSON", "模型输出无法通过 JSON 和字段校验；未生成替代 AI 结论")
