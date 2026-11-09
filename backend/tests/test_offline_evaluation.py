import json
from copy import deepcopy
from pathlib import Path

import pytest
from evaluation.dataset import (
    DATASETS_ROOT,
    _validate_production_isolation,
    _validate_record,
    read_dataset,
    validate_dataset,
)
from evaluation.metrics import (
    element_metrics,
    evaluate_dataset,
    missing_metrics,
    risk_metrics,
    standard_metrics,
)
from evaluation.reporting import write_report_bundle
from evaluation.run_dataset import (
    RealLLMNotAllowed,
    build_parser,
    ensure_provider_allowed,
    resume_action,
    review_duration,
)


def test_contracts_v1_dataset_validator_and_distribution():
    result = validate_dataset("contracts_v1")

    assert result["valid"] is True
    assert result["contract_count"] == 30
    assert result["type_distribution"] == {
        "LEASE": 6,
        "PURCHASE": 6,
        "SALES": 6,
        "SERVICE": 6,
        "TECHNOLOGY": 6,
    }
    assert result["tier_distribution"] == {"HIGH": 10, "LOW": 10, "MEDIUM": 10}
    assert min(result["risk_distribution"].values()) >= 3

    manifest, records, base = read_dataset("contracts_v1")
    assert manifest["document_format"] == "DOCX"
    assert all((base / item["document"]).suffix.lower() == ".docx" for item in manifest["contracts"])
    partial = [row for row in records if row["standard_clause_expectations"]["合同主体"] == "PARTIAL_MATCH"]
    assert len(partial) == 5
    assert all(
        "MISSING_STANDARD_合同主体" not in {item["code"] for item in row["missing_clauses"]}
        for row in partial
    )


def test_production_pipeline_cannot_reference_ground_truth(tmp_path: Path):
    pipeline = tmp_path / "backend" / "app" / "services" / "pipeline.py"
    pipeline.parent.mkdir(parents=True)
    pipeline.write_text("path = 'evaluation/datasets/contracts_v1/ground_truth'", encoding="utf-8")
    errors: list[str] = []

    _validate_production_isolation(tmp_path, errors)

    assert errors == ["生产审核代码引用Ground Truth：backend\\app\\services\\pipeline.py"]


def test_dataset_validator_rejects_bad_evidence_date_and_amount():
    manifest, records, base = read_dataset("contracts_v1")
    record = deepcopy(records[0])
    record["risks"] = [
        {
            "canonical_type": "LONG_PAYMENT_TERM",
            "level": "MEDIUM",
            "evidence": "正文中不存在的风险证据",
        }
    ]
    record["elements"]["signing_date"] = "2026年2月31日"
    record["elements"]["amount"] = "金额待定"
    errors: list[str] = []

    _validate_record(record, base, manifest["contracts"][0], errors)

    assert any("风险证据不在合同正文" in item for item in errors)
    assert any("signing_date无法归一化" in item for item in errors)
    assert any("amount无法归一化" in item for item in errors)


def test_element_exact_and_normalized_metrics():
    truth = [
        {
            "contract_id": "PUR-001",
            "elements": {
                "party_a": {"raw": "Ａ公司", "normalized": "A公司"},
                "amount": {"raw": "人民币100,000元", "normalized": 100000, "currency": "CNY"},
                "signing_date": {"raw": "2026年9月1日", "normalized": "2026-09-01"},
                "payment_cycle": {"raw": "验收完成后180日支付"},
            },
        }
    ]
    predictions = [
        {
            "contract_id": "PUR-001",
            "prediction": {
                "elements": {
                    "party_a": {"raw": "A 公 司"},
                    "amount": {"raw": "壹拾万元人民币"},
                    "signing_date": {"raw": "2026/09/01"},
                    "payment_cycle": {"raw": "验收后六个月内支付"},
                }
            },
        }
    ]

    result = element_metrics(truth, predictions)

    assert result["exact"]["f1"] == 0
    assert result["normalized"]["precision"] == 1
    assert result["normalized"]["recall"] == 1
    assert result["normalized"]["f1"] == 1
    assert {row["field"]: row["accuracy"] for row in result["normalized"]["per_field"]} == {
        "amount": 1,
        "party_a": 1,
        "payment_cycle": 1,
        "signing_date": 1,
    }


def test_classification_maps_production_types_to_dataset_families():
    truth = [
        {"contract_id": "SER-001", "contract_type": "SERVICE", "elements": {}},
        {"contract_id": "TEC-001", "contract_type": "TECHNOLOGY", "elements": {}},
    ]
    predictions = [
        {"contract_id": "SER-001", "prediction": {"contract_type": "OUTSOURCING"}},
        {"contract_id": "TEC-001", "prediction": {"contract_type": "SOFTWARE"}},
    ]

    result = evaluate_dataset(truth, predictions)

    assert result["classification"]["accuracy"] == 1
    assert result["classification"]["prediction_family_mapping"]["TECH_SERVICE"] == "TECHNOLOGY"


def test_risk_metrics_deduplicate_canonical_type_and_calculate_micro_macro():
    truth = [
        {"contract_id": "A", "risks": [{"canonical_type": "LONG_PAYMENT_TERM"}]},
        {"contract_id": "B", "risks": [{"canonical_type": "SUBJECTIVE_ACCEPTANCE"}]},
    ]
    predictions = [
        {
            "contract_id": "A",
            "prediction": {
                "risks": [
                    {"canonical_type": "LONG_PAYMENT"},
                    {"canonical_type": "LONG_PAYMENT_TERM"},
                ]
            },
        },
        {"contract_id": "B", "prediction": {"risks": []}},
    ]

    result = risk_metrics(truth, predictions)

    assert result["micro"] == {
        "support": 2,
        "tp": 1,
        "fp": 0,
        "fn": 1,
        "precision": 1,
        "recall": 0.5,
        "f1": 0.666667,
    }
    assert result["macro"] == {"precision": 0.5, "recall": 0.5, "f1": 0.5, "label_count": 2}
    assert result["per_contract"] == [
        {
            "contract_id": "A",
            "support": 1,
            "tp": 1,
            "fp": 0,
            "fn": 0,
            "precision": 1,
            "recall": 1,
            "f1": 1.0,
        },
        {
            "contract_id": "B",
            "support": 1,
            "tp": 0,
            "fp": 0,
            "fn": 1,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
        },
    ]


def test_missing_metrics_separate_required_and_standard_items():
    truth = [
        {
            "contract_id": "A",
            "missing_clauses": [
                {"code": "MISSING_LIABILITY_CAP", "missing_type": "KEY_REQUIRED_MISSING"},
                {"code": "MISSING_STANDARD_通知送达", "missing_type": "STANDARD_ITEM_MISSING"},
            ],
        }
    ]
    predictions = [
        {
            "contract_id": "A",
            "prediction": {
                "missing_clauses": [
                    {"code": "MISSING_LIABILITY_CAP", "missing_type": "KEY_REQUIRED_MISSING"},
                    {"code": "MISSING_STANDARD_通知送达", "missing_type": "STANDARD_ITEM_MISSING"},
                    {"code": "MISSING_STANDARD_合同主体", "missing_type": "STANDARD_ITEM_MISSING"},
                ]
            },
        }
    ]

    result = missing_metrics(truth, predictions)

    assert result["overall"]["precision"] == 0.666667
    assert result["overall"]["recall"] == 1
    assert result["KEY_REQUIRED_MISSING"]["f1"] == 1
    assert result["STANDARD_ITEM_MISSING"]["precision"] == 0.5


def test_standard_status_accuracy_and_confusion_matrix():
    truth = [
        {
            "contract_id": "A",
            "standard_clause_expectations": {"合同主体": "PARTIAL_MATCH", "责任上限": "MATCH"},
        }
    ]
    predictions = [
        {
            "contract_id": "A",
            "prediction": {
                "standard_clause_expectations": {"合同主体": "MISSING", "责任上限": "MATCH"}
            },
        }
    ]

    result = standard_metrics(truth, predictions)

    assert result["accuracy"] == 0.5
    assert {tuple(item.values()) for item in result["confusion"]} == {
        ("MATCH", "MATCH", 1),
        ("PARTIAL_MATCH", "MISSING", 1),
    }


def test_resume_actions_cover_success_failure_and_interruption():
    assert build_parser().parse_args([]).mode == "existing-results"
    assert resume_action(None, retry_failed=False) == "START"
    assert resume_action({"status": "SUCCESS"}, retry_failed=False) == "SKIP"
    assert resume_action({"status": "FAILED"}, retry_failed=False) == "SKIP"
    assert resume_action({"status": "FAILED"}, retry_failed=True) == "START"
    assert (
        resume_action(
            {"status": "INTERRUPTED", "contract_id": "A", "contract_id_numeric": 42},
            retry_failed=False,
        )
        == "RESUME"
    )
    assert resume_action({"status": "INTERRUPTED", "contract_id": "A"}, retry_failed=False) == "START"
    assert review_duration(
        {"started_at": "2026-09-12T10:00:00+08:00", "finished_at": "2026-09-12T10:06:01+08:00"},
        0,
    ) == 361.0


def test_real_llm_requires_explicit_gate_and_prints_cost_warning():
    status = {"llm": {"provider": "qwen", "model": "qwen-plus", "mock": False}}
    with pytest.raises(RealLLMNotAllowed):
        ensure_provider_allowed(status, allow_real_llm=False, dataset_size=30)

    messages: list[str] = []
    assert ensure_provider_allowed(status, True, 30, messages.append) == ("qwen", "qwen-plus")
    assert messages == [
        "WARNING:",
        "Real LLM evaluation may incur API cost.",
        "Dataset: 30 contracts",
        "Provider: qwen",
        "Model: qwen-plus",
    ]
    assert ensure_provider_allowed(
        {"llm": {"provider": "mock", "model": "mock-keyword-v1", "mock": True}},
        False,
        30,
        messages.append,
    ) == ("mock", "mock-keyword-v1")


def test_report_bundle_has_all_required_files(tmp_path: Path):
    manifest, truth, _ = read_dataset("contracts_v1", DATASETS_ROOT)
    prediction = {
        "contract_id": truth[0]["contract_id"],
        "status": "SUCCESS",
        "provider": "mock",
        "model": "mock-keyword-v1",
        "duration_seconds": 1.5,
        "degraded_stages": [],
        "llm_errors": [],
        "prediction": {
            "contract_type": truth[0]["contract_type"],
            "elements": truth[0]["elements"],
            "risks": truth[0]["risks"],
            "missing_clauses": truth[0]["missing_clauses"],
            "standard_clause_expectations": truth[0]["standard_clause_expectations"],
        },
    }
    summary = write_report_bundle(
        tmp_path,
        manifest,
        truth,
        [prediction],
        evaluate_dataset(truth, [prediction]),
    )

    expected = {
        "summary.json",
        "per_contract.json",
        "per_risk_type.csv",
        "element_metrics.csv",
        "standard_clause_confusion.csv",
        "errors.json",
        "REPORT.md",
    }
    assert {path.name for path in tmp_path.iterdir()} == expected
    assert json.loads((tmp_path / "summary.json").read_text(encoding="utf-8")) == summary
    assert "不代表真实业务准确率" in (tmp_path / "REPORT.md").read_text(encoding="utf-8")
