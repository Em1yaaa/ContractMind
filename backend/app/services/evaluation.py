import hashlib
import json
import re
import shutil
import threading
import uuid
from pathlib import Path

from sqlalchemy import select

from app.core.config import ROOT, get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.models import Contract, Evaluation, Feedback, ReviewTask
from app.repositories.contracts import contract_result
from app.risk_engine.taxonomy import canonical_risk_type
from app.services.pipeline import ReviewPipeline

evaluation_lock = threading.Lock()


def read_records(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    records = (
        [json.loads(line) for line in text.splitlines() if line.strip()]
        if path.suffix == ".jsonl"
        else json.loads(text)
    )
    if not isinstance(records, list) or any(not isinstance(r, dict) or "id" not in r for r in records):
        raise ValueError("数据必须为包含唯一 id 的记录数组或 JSONL")
    if len({str(r["id"]) for r in records}) != len(records):
        raise ValueError("数据集包含重复 id")
    return records


def normalize(value: object) -> str:
    return re.sub(r"\s+", "", str(value or "")).replace("，", ",").strip()


def prf(expected: set, predicted: set) -> dict:
    tp = len(expected & predicted)
    fp, fn = len(predicted - expected), len(expected - predicted)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(2 * precision * recall / (precision + recall), 6) if precision + recall else 0.0,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
    }


def canonical_risk_metrics(predicted: list[str], ground_truth: list[str]) -> dict:
    expected = {canonical_risk_type(item) for item in ground_truth}
    actual = {canonical_risk_type(item) for item in predicted}
    result = prf(expected, actual)
    return {
        "tp": result["true_positive"],
        "fp": result["false_positive"],
        "fn": result["false_negative"],
        "precision": result["precision"],
        "recall": result["recall"],
        "f1": result["f1"],
    }


def evaluate_records(truth: list[dict], predictions: list[dict]) -> dict:
    if not truth:
        raise ValueError("Ground Truth 不能为空")
    if len({str(row["id"]) for row in truth}) != len(truth) or len(
        {str(row["id"]) for row in predictions}
    ) != len(predictions):
        raise ValueError("记录 id 必须唯一")
    predicted = {str(row["id"]): row for row in predictions}
    expected_elements_exact, predicted_elements_exact = set(), set()
    expected_elements, predicted_elements, expected_risks, predicted_risks = set(), set(), set(), set()
    expected_missing, predicted_missing = set(), set()
    correct = 0
    for row in truth:
        sample_id = str(row["id"])
        prediction = predicted.get(sample_id, {})
        correct += row.get("contract_type") == prediction.get("contract_type")
        for key, value in row.get("elements", {}).items():
            if value is not None:
                expected_elements_exact.add((sample_id, key, str(value)))
                expected_elements.add((sample_id, key, normalize(value)))
        for key, prediction_value in prediction.get("elements", {}).items():
            if prediction_value is not None:
                predicted_elements_exact.add((sample_id, key, str(prediction_value)))
                predicted_elements.add((sample_id, key, normalize(prediction_value)))
        expected_risks.update(
            (sample_id, canonical_risk_type(str(risk))) for risk in row.get("risks", [])
        )
        predicted_risks.update(
            (sample_id, canonical_risk_type(str(risk))) for risk in prediction.get("risks", [])
        )
        if "missing" in row:
            expected_missing.update((sample_id, str(item)) for item in row.get("missing", []))
            predicted_missing.update((sample_id, str(item)) for item in prediction.get("missing", []))
    return {
        "classification_accuracy": round(correct / len(truth), 6),
        "classification_correct": correct,
        "sample_count": len(truth),
        "elements": prf(expected_elements, predicted_elements),
        "elements_exact": prf(expected_elements_exact, predicted_elements_exact),
        "elements_normalized": prf(expected_elements, predicted_elements),
        "risks": prf(expected_risks, predicted_risks),
        "missing": prf(expected_missing, predicted_missing),
        "missing_predictions": [r["id"] for r in truth if str(r["id"]) not in predicted],
        "extra_prediction_ids": sorted(set(predicted) - {str(r["id"]) for r in truth}),
        "metric_version": "micro-canonical-v2",
    }


def run_demo_evaluation(user_id: int) -> Evaluation:
    settings = get_settings()
    if settings.llm_provider != "mock" or settings.vision_provider != "none":
        raise AppError(
            "MOCK_REQUIRED",
            "合成演示评测仅允许 LLM_PROVIDER=mock 且 VISION_PROVIDER=none，以避免真实 API 消费",
            409,
        )
    if not evaluation_lock.acquire(blocking=False):
        raise AppError("EVALUATION_RUNNING", "合成评测正在运行，请稍后刷新", 409)
    try:
        dataset = ROOT / "evaluation" / "ground_truth.json"
        truth = read_records(dataset)
        predictions, task_ids = [], []
        for row in truth:
            source = (ROOT / "demo_data" / row["file"]).resolve()
            if not source.is_relative_to((ROOT / "demo_data").resolve()) or not source.is_file():
                raise AppError("INVALID_FILE", "评测数据集文件路径无效")
            stored = uuid.uuid4().hex + source.suffix
            shutil.copyfile(source, settings.storage_root / "contracts" / stored)
            with SessionLocal() as db:
                contract = Contract(
                    owner_id=user_id,
                    name=f"[合成评测] {row['id']}",
                    original_filename=source.name,
                    stored_filename=stored,
                    file_type=source.suffix.lstrip("."),
                    file_size=source.stat().st_size,
                    sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                )
                db.add(contract)
                db.commit()
                contract_id = contract.id
            ReviewPipeline().run(contract_id)
            with SessionLocal() as db:
                result = contract_result(db, db.get(Contract, contract_id))
                if result["task"]:
                    task_ids.append(result["task"]["id"])
                predictions.append(
                    {
                        "id": row["id"],
                        "contract_type": result["contract_type"] if result["status"] == "COMPLETED" else None,
                        "elements": {
                            e["key"]: e["normalized_value"] or e["value"]
                            for e in result["elements"]
                            if e["value"] is not None
                        },
                        "risks": sorted({r["risk_type"] for r in result["risks"]}),
                        "missing": sorted(
                            {
                                item["missing_code"]
                                for item in result["missing_clauses"]
                                if item["missing_type"] == "KEY_REQUIRED_MISSING"
                            }
                        ),
                        "contract_id": contract_id,
                        "task_id": result["task"]["id"] if result["task"] else None,
                        "status": result["status"],
                    }
                )
        metrics = evaluate_records(truth, predictions)
        with SessionLocal() as db:
            task = db.get(ReviewTask, task_ids[0])
            evaluation = Evaluation(
                created_by=user_id,
                dataset_name="A24 Synthetic Demo v1",
                dataset_hash=hashlib.sha256(dataset.read_bytes()).hexdigest(),
                provider="mock",
                model=task.model,
                prompt_version=task.prompt_version,
                sample_count=len(truth),
                metrics=metrics,
                synthetic=True,
                feedback_ids=list(db.scalars(select(Feedback.id))),
                review_task_ids=task_ids,
            )
            db.add(evaluation)
            db.commit()
            output = {
                "evaluation_id": evaluation.id,
                "dataset": evaluation.dataset_name,
                "synthetic": True,
                "provider": evaluation.provider,
                "model": evaluation.model,
                "prompt_version": evaluation.prompt_version,
                "metrics": metrics,
            }
        (ROOT / "evaluation" / "predictions.json").write_text(
            json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (ROOT / "evaluation" / "evaluation_result.json").write_text(
            json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return evaluation
    finally:
        evaluation_lock.release()
