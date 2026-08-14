from pathlib import Path

from evaluation.common import join_gold_predictions, metadata, not_evaluated, read_jsonl, write_json, write_jsonl
from evaluation.metrics import classification_details


def run(directory: Path = Path(__file__).parent) -> dict:
    gold, predictions = read_jsonl(directory / "dataset.jsonl"), read_jsonl(directory / "predictions.jsonl")
    if not gold or not predictions:
        write_jsonl(directory / "errors.jsonl", [])
        return not_evaluated(directory, "需要独立人工标注的 gold 数据和冻结 Prompt 后的预测数据")
    pairs = join_gold_predictions(gold, predictions)
    rows = [{"sampleId": g["sampleId"], "expectedType": g["expectedType"], "predictedType": p["predictedType"]} for g, p in pairs]
    result = {"status": "EVALUATED", "sampleCount": len(rows), **classification_details(rows), "run": metadata(predictions)}
    write_json(directory / "metrics.json", result)
    write_jsonl(directory / "errors.jsonl", [row for row in rows if row["expectedType"] != row["predictedType"]])
    (directory / "metrics.md").write_text(f"# 分类评测\n\n样本：{len(rows)}\n\nAccuracy：{result['accuracy']:.4f}\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(run())
