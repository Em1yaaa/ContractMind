from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number} must contain a JSON object")
            rows.append(value)
    return rows


def join_gold_predictions(gold: list[dict], predictions: list[dict]) -> list[tuple[dict, dict]]:
    gold_by_id = _unique_by_id(gold, "gold")
    prediction_by_id = _unique_by_id(predictions, "prediction")
    if set(gold_by_id) != set(prediction_by_id):
        missing = sorted(set(gold_by_id) - set(prediction_by_id))
        extra = sorted(set(prediction_by_id) - set(gold_by_id))
        raise ValueError(f"prediction IDs do not match gold IDs; missing={missing}, extra={extra}")
    return [(gold_by_id[key], prediction_by_id[key]) for key in sorted(gold_by_id)]


def _unique_by_id(rows: list[dict], label: str) -> dict[str, dict]:
    result = {}
    for row in rows:
        sample_id = str(row.get("sampleId", "")).strip()
        if not sample_id or sample_id in result:
            raise ValueError(f"{label} sampleId must be non-empty and unique")
        result[sample_id] = row
    return result


def metadata(predictions: list[dict]) -> dict:
    required = ("modelName", "promptVersion", "executedAt")
    for row in predictions:
        missing = [key for key in required if not row.get(key)]
        if missing:
            raise ValueError(f"prediction {row.get('sampleId')} lacks metadata: {missing}")
    return {
        "modelNames": sorted({row["modelName"] for row in predictions}),
        "promptVersions": sorted({row["promptVersion"] for row in predictions}),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalLatencyMs": sum(int(row.get("latencyMs", 0)) for row in predictions),
        "inputTokens": sum(int(row.get("inputTokens", 0)) for row in predictions),
        "outputTokens": sum(int(row.get("outputTokens", 0)) for row in predictions),
        "failedRequests": sum(row.get("requestStatus", "SUCCESS") != "SUCCESS" for row in predictions),
    }


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def not_evaluated(directory: Path, reason: str) -> dict:
    result = {"status": "NOT_EVALUATED", "reason": reason, "sampleCount": 0}
    write_json(directory / "metrics.json", result)
    (directory / "metrics.md").write_text(
        f"# 评测结果\n\n状态：`NOT_EVALUATED`\n\n原因：{reason}\n", encoding="utf-8"
    )
    return result
