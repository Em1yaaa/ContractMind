from pathlib import Path

from evaluation.common import join_gold_predictions, metadata, not_evaluated, read_jsonl, write_json, write_jsonl
from evaluation.metrics import micro_prf, per_label_prf


def _items(fields: dict) -> list[str]:
    return [f"{key}={str(value).strip()}" for key, value in fields.items() if str(value).strip()]


def run(directory: Path = Path(__file__).parent) -> dict:
    gold, predictions = read_jsonl(directory / "dataset.jsonl"), read_jsonl(directory / "predictions.jsonl")
    if not gold or not predictions:
        write_jsonl(directory / "field-errors.jsonl", [])
        return not_evaluated(directory, "需要独立人工标注的字段 gold 数据和模型预测数据")
    pairs = join_gold_predictions(gold, predictions)
    rows = [{"sampleId": g["sampleId"], "expected": _items(g["expectedFields"]), "predicted": _items(p["predictedFields"])} for g, p in pairs]
    result = {"status": "EVALUATED", "sampleCount": len(rows), "micro": micro_prf(rows, "expected", "predicted"), "perFieldValue": per_label_prf(rows, "expected", "predicted"), "run": metadata(predictions)}
    write_json(directory / "metrics.json", result)
    write_jsonl(directory / "field-errors.jsonl", [row for row in rows if row["expected"] != row["predicted"]])
    (directory / "metrics.md").write_text(f"# 要素评测\n\n样本：{len(rows)}\n\nMicro F1：{result['micro']['f1']:.4f}\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(run())
