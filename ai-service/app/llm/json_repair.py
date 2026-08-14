import json
import re
from typing import Any


def parse_json_with_limited_repair(content: str, repair_attempts: int) -> dict[str, Any]:
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        if repair_attempts < 1:
            raise
        candidate = content.strip()
        if candidate.startswith("```"):
            candidate = re.sub(r"^```(?:json)?\s*|\s*```$", "", candidate, flags=re.I)
        start, end = candidate.find("{"), candidate.rfind("}")
        if start < 0 or end <= start:
            raise
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate[start : end + 1])
        value = json.loads(candidate)
    if not isinstance(value, dict):
        raise ValueError("Model output must be a JSON object")
    return value
