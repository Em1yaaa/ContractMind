import json
from pathlib import Path

from evaluation.classification.run_evaluation import run


def test_empty_dataset_stays_not_evaluated(tmp_path: Path) -> None:
    (tmp_path / "dataset.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "predictions.jsonl").write_text("", encoding="utf-8")
    assert run(tmp_path)["status"] == "NOT_EVALUATED"
    assert json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))["sampleCount"] == 0


def test_gold_and_predictions_are_joined_by_stable_sample_id(tmp_path: Path) -> None:
    (tmp_path / "dataset.jsonl").write_text('{"sampleId":"S-1","expectedType":"NDA"}\n', encoding="utf-8")
    (tmp_path / "predictions.jsonl").write_text(
        '{"sampleId":"S-1","predictedType":"NDA","modelName":"qwen-plus","promptVersion":"classification-v1","executedAt":"2026-07-18T00:00:00Z"}\n',
        encoding="utf-8",
    )
    assert run(tmp_path)["accuracy"] == 1.0
