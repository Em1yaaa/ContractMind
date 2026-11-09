import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def report_markdown(manifest: dict, records: list[dict], results: list[dict], summary: dict) -> str:
    metrics = summary["metrics"]
    risks = metrics["risks"]
    elements = metrics["elements"]["normalized"]
    missing = metrics["missing_clauses"]["overall"]
    standards = metrics["standard_clauses"]
    operations = metrics["operations"]
    successful = [row for row in results if row.get("status") == "SUCCESS"]
    provider = next((row.get("provider") for row in successful if row.get("provider")), "未提供")
    model = next((row.get("model") for row in successful if row.get("model")), "未提供")
    type_distribution = Counter(row["contract_type"] for row in records)
    tier_distribution = Counter(row["risk_tier"] for row in records)
    risk_distribution = Counter(
        risk["canonical_type"] for row in records for risk in row.get("risks", [])
    )
    weakest = sorted(
        (item for item in risks["per_type"] if item["support"]),
        key=lambda item: (item["f1"], -item["support"], item["risk_type"]),
    )[:5]
    generated = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    lines = [
        f"# {manifest.get('name', manifest.get('dataset_id', '合同审核评测'))}报告",
        "",
        f"生成时间：{generated}",
        "",
        "> 本报告来自人工可控合成电子DOCX数据集，用于工程回归和比赛材料准备，不代表真实业务准确率。",
        "",
        "## 评测概况",
        "",
        f"- 数据集：{manifest.get('dataset_id')}",
        f"- 数据集规模：{len(records)}份；取得结果：{len(results)}份；成功：{len(successful)}份",
        f"- 合同类型分布：{', '.join(f'{key}={value}' for key, value in sorted(type_distribution.items()))}",
        f"- 风险等级分布：{', '.join(f'{key}={value}' for key, value in sorted(tier_distribution.items()))}",
        f"- Provider：{provider}",
        f"- Model：{model}",
        "",
        "## 核心指标",
        "",
        "| 指标 | 结果 |",
        "|---|---:|",
        f"| 合同分类 Accuracy | {_percent(metrics['classification']['accuracy'])} |",
        f"| 关键要素 Normalized F1 | {_percent(elements['f1'])} |",
        f"| 风险 Micro Precision | {_percent(risks['micro']['precision'])} |",
        f"| 风险 Micro Recall | {_percent(risks['micro']['recall'])} |",
        f"| 风险 Micro F1 | {_percent(risks['micro']['f1'])} |",
        f"| 风险 Macro F1 | {_percent(risks['macro']['f1'])} |",
        f"| Missing Clause F1 | {_percent(missing['f1'])} |",
        f"| 标准条款状态 Accuracy | {_percent(standards['accuracy'])} |",
        f"| 平均审核耗时 | {operations['average_duration_seconds']:.3f}秒 |",
        f"| P95审核耗时 | {operations['p95_duration_seconds']:.3f}秒 |",
        f"| DEGRADED比例 | {_percent(operations['degraded_rate'])} |",
        f"| LLM_TIMEOUT比例 | {_percent(operations['llm_timeout_rate'])} |",
        f"| LLM_ERROR比例 | {_percent(operations['llm_error_rate'])} |",
        "",
        "## Ground Truth风险分布",
        "",
        "| Canonical risk type | Support |",
        "|---|---:|",
    ]
    lines.extend(f"| {risk_type} | {support} |" for risk_type, support in sorted(risk_distribution.items()))
    lines.extend(
        [
            "",
            "## 表现最差的5个风险类型",
            "",
            "| Risk type | Support | Precision | Recall | F1 |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    if weakest:
        lines.extend(
            f"| {item['risk_type']} | {item['support']} | {_percent(item['precision'])} | "
            f"{_percent(item['recall'])} | {_percent(item['f1'])} |"
            for item in weakest
        )
    else:
        lines.append("| 暂无成功预测 | 0 | 0.00% | 0.00% | 0.00% |")
    lines.extend(
        [
            "",
            "## 解读边界",
            "",
            "- 风险按每份合同内的canonical type去重后计分，重复Finding不会增加FP。",
            "- 要素同时输出原始值Exact与字段归一化结果；日期、金额、主体名称和付款周期采用字段规则。",
            "- KEY_REQUIRED_MISSING与STANDARD_ITEM_MISSING分别统计，PARTIAL_MATCH不计为MISSING。",
            "- 扫描件、OCR、印章和签名不属于本数据集主指标，后续应由scan_robustness_v1单独评测。",
            "",
        ]
    )
    return "\n".join(lines)


def write_report_bundle(
    run_dir: Path,
    manifest: dict,
    truth: list[dict],
    results: list[dict],
    metrics: dict,
) -> dict:
    summary = {
        "dataset": manifest.get("dataset_id"),
        "synthetic": manifest.get("synthetic", True),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "result_count": len(results),
        "metrics": metrics,
    }
    write_json(run_dir / "summary.json", summary)
    result_by_id = {str(row.get("contract_id")): row for row in results}
    risk_by_id = {row["contract_id"]: row for row in metrics["risks"]["per_contract"]}
    per_contract = []
    for record in truth:
        contract_id = str(record["contract_id"])
        result = result_by_id.get(contract_id) or {
            "contract_id": contract_id,
            "status": "NO_RESULT",
            "prediction": None,
        }
        per_contract.append({**result, "evaluation": {"risk": risk_by_id[contract_id]}})
    for contract_id in sorted(set(result_by_id) - {str(row["contract_id"]) for row in truth}):
        per_contract.append({**result_by_id[contract_id], "evaluation": {"risk": None}})
    write_json(run_dir / "per_contract.json", per_contract)
    write_csv(
        run_dir / "per_risk_type.csv",
        metrics["risks"]["per_type"],
        ["risk_type", "support", "tp", "fp", "fn", "precision", "recall", "f1"],
    )
    rows = []
    for mode in ("exact", "normalized"):
        rows.extend({"mode": mode, **item} for item in metrics["elements"][mode]["per_field"])
    write_csv(
        run_dir / "element_metrics.csv",
        rows,
        ["mode", "field", "support", "tp", "fp", "fn", "precision", "recall", "f1", "accuracy"],
    )
    write_csv(
        run_dir / "standard_clause_confusion.csv",
        metrics["standard_clauses"]["confusion"],
        ["ground_truth", "predicted", "count"],
    )
    errors = [
        {
            "contract_id": row.get("contract_id"),
            "status": row.get("status"),
            "error": row.get("error"),
            "llm_errors": row.get("llm_errors", []),
            "degraded_stages": row.get("degraded_stages", []),
        }
        for row in results
        if row.get("status") != "SUCCESS" or row.get("llm_errors")
    ]
    completed_ids = {str(row.get("contract_id")) for row in results}
    errors.extend(
        {
            "contract_id": str(row["contract_id"]),
            "status": "NO_RESULT",
            "error": {"code": "NO_RESULT", "message": "该合同尚无审核结果"},
            "llm_errors": [],
            "degraded_stages": [],
        }
        for row in truth
        if str(row["contract_id"]) not in completed_ids
    )
    write_json(run_dir / "errors.json", errors)
    (run_dir / "REPORT.md").write_text(
        report_markdown(manifest, truth, results, summary), encoding="utf-8"
    )
    return summary
