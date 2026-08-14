from pathlib import Path

from evaluation.common import join_gold_predictions, metadata, not_evaluated, read_jsonl, write_json, write_jsonl
from evaluation.metrics import micro_prf, per_label_prf


def run(directory: Path = Path(__file__).parent) -> dict:
    gold, predictions = read_jsonl(directory / "dataset.jsonl"), read_jsonl(directory / "predictions.jsonl")
    if not gold or not predictions:
        write_jsonl(directory / "false-positive.jsonl", [])
        write_jsonl(directory / "false-negative.jsonl", [])
        return not_evaluated(directory, "需要覆盖正负样本的独立人工风险标注和模型预测")
    pairs = join_gold_predictions(gold, predictions)
    rows = [{"sampleId": g["sampleId"], "expected": sorted(set(g["expectedRisks"])), "predicted": sorted(set(p["predictedRisks"]))} for g, p in pairs]
    result = {"status": "EVALUATED", "sampleCount": len(rows), "micro": micro_prf(rows, "expected", "predicted"), "perRisk": per_label_prf(rows, "expected", "predicted"), "run": metadata(predictions)}
    write_json(directory / "metrics.json", result)
    write_jsonl(directory / "false-positive.jsonl", [{"sampleId": r["sampleId"], "riskType": value} for r in rows for value in set(r["predicted"]) - set(r["expected"])])
    write_jsonl(directory / "false-negative.jsonl", [{"sampleId": r["sampleId"], "riskType": value} for r in rows for value in set(r["expected"]) - set(r["predicted"])])
    (directory / "metrics.md").write_text(f"# 风险评测\n\n样本：{len(rows)}\n\nPrecision：{result['micro']['precision']:.4f}\n\nRecall：{result['micro']['recall']:.4f}\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(run())
