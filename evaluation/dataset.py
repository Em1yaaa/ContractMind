import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from app.risk_engine.taxonomy import CANONICAL_RISK_NAMES, canonical_risk_type
from docx import Document

from evaluation.normalization import normalize_amount, normalize_date, text_value

ROOT = Path(__file__).resolve().parents[1]
DATASETS_ROOT = ROOT / "evaluation" / "datasets"
VALID_CONTRACT_TYPES = {"PURCHASE", "SALES", "SERVICE", "TECHNOLOGY", "LEASE"}
VALID_RISK_TIERS = {"LOW", "MEDIUM", "HIGH"}
VALID_STANDARD_STATUSES = {"MATCH", "PARTIAL_MATCH", "DEVIATION", "MISSING"}
VALID_MISSING_TYPES = {"KEY_REQUIRED_MISSING", "STANDARD_ITEM_MISSING"}
PRIMARY_RISK_TYPES = {
    "LONG_PAYMENT_TERM",
    "SUBJECTIVE_ACCEPTANCE",
    "EXCESSIVE_LIQUIDATED_DAMAGES",
    "UNLIMITED_LIABILITY",
    "ASYMMETRIC_LIABILITY",
    "UNILATERAL_TERMINATION",
    "UNILATERAL_MODIFICATION",
    "OVERBROAD_IP_OWNERSHIP",
    "OVERBROAD_CONFIDENTIALITY",
}
MISSING_TO_STANDARD = {
    "MISSING_LIABILITY_CAP": "责任上限",
    "MISSING_DISPUTE_RESOLUTION": "争议解决",
    "MISSING_FORCE_MAJEURE": "不可抗力",
    "MISSING_STANDARD_通知送达": "通知送达",
    "MISSING_STANDARD_合同变更": "合同变更",
}


class DatasetValidationError(ValueError):
    pass


def dataset_path(name: str, root: Path = DATASETS_ROOT) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise DatasetValidationError("数据集名称只能包含字母、数字、下划线和连字符")
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise DatasetValidationError("数据集路径越界")
    return path


def document_text(path: Path) -> str:
    document = Document(path)
    values = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        values.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
    return "\n".join(value for value in values if value.strip())


def read_dataset(name: str, root: Path = DATASETS_ROOT) -> tuple[dict, list[dict], Path]:
    base = dataset_path(name, root)
    manifest_path = base / "manifest.json"
    if not manifest_path.is_file():
        raise DatasetValidationError(f"缺少数据集清单：{manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = []
    for entry in manifest.get("contracts", []):
        target = (base / entry["ground_truth"]).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise DatasetValidationError(f"Ground Truth文件无效：{entry.get('ground_truth')}")
        records.append(json.loads(target.read_text(encoding="utf-8")))
    return manifest, records, base


def _validate_record(record: dict, base: Path, entry: dict, errors: list[str]) -> None:
    contract_id = str(record.get("contract_id") or "")
    document_path = (base / entry.get("document", "")).resolve()
    if not document_path.is_relative_to(base) or not document_path.is_file():
        errors.append(f"{contract_id}: DOCX文件不存在")
        return
    if document_path.suffix.lower() != ".docx":
        errors.append(f"{contract_id}: 主评测集只允许DOCX")
    text = document_text(document_path)
    if any(label in text for label in ("风险类型", "这是高风险", "测试标签", "Ground Truth")):
        errors.append(f"{contract_id}: 合同正文包含评测标签")
    expected_hash = entry.get("sha256")
    if expected_hash and hashlib.sha256(document_path.read_bytes()).hexdigest() != expected_hash:
        errors.append(f"{contract_id}: DOCX哈希与manifest不一致")
    if record.get("document") != document_path.name:
        errors.append(f"{contract_id}: Ground Truth文档名与manifest不一致")

    if record.get("contract_type") not in VALID_CONTRACT_TYPES:
        errors.append(f"{contract_id}: contract_type不合法")
    if record.get("risk_tier") not in VALID_RISK_TIERS:
        errors.append(f"{contract_id}: risk_tier不合法")
    elements = record.get("elements") or {}
    for field in (
        "contract_name",
        "contract_number",
        "party_a",
        "party_b",
        "amount",
        "signing_date",
        "start_date",
        "end_date",
        "payment_method",
        "payment_cycle",
    ):
        raw = str(text_value(elements.get(field)) or "").strip()
        if not raw:
            errors.append(f"{contract_id}: 缺少关键要素标注{field}")
        elif raw not in text:
            errors.append(f"{contract_id}: {field}原值不在合同正文")
    if "甲方（盖章）" not in text or "乙方（盖章）" not in text:
        errors.append(f"{contract_id}: 缺少完整签字区域")
    normalized_dates = {}
    for field in ("signing_date", "start_date", "end_date"):
        normalized_dates[field] = normalize_date(elements.get(field))
        if not normalized_dates[field]:
            errors.append(f"{contract_id}: {field}无法归一化")
    if (
        normalized_dates.get("start_date")
        and normalized_dates.get("end_date")
        and normalized_dates["start_date"] > normalized_dates["end_date"]
    ):
        errors.append(f"{contract_id}: 履行结束日期早于开始日期")
    if not normalize_amount(elements.get("amount")):
        errors.append(f"{contract_id}: amount无法归一化")

    risk_types = []
    for risk in record.get("risks", []):
        canonical = canonical_risk_type(str(risk.get("canonical_type") or ""))
        risk_types.append(canonical)
        if canonical not in CANONICAL_RISK_NAMES or canonical != risk.get("canonical_type"):
            errors.append(f"{contract_id}: canonical risk不合法：{risk.get('canonical_type')}")
        if risk.get("level") not in VALID_RISK_TIERS:
            errors.append(f"{contract_id}: 风险等级不合法：{risk.get('level')}")
        evidence = str(risk.get("evidence") or "").strip()
        if not evidence or evidence not in text:
            errors.append(f"{contract_id}: 风险证据不在合同正文：{canonical}")
    if len(set(risk_types)) != len(risk_types):
        errors.append(f"{contract_id}: Ground Truth存在重复canonical risk")

    expectations = record.get("standard_clause_expectations") or {}
    for name, status in expectations.items():
        if status not in VALID_STANDARD_STATUSES:
            errors.append(f"{contract_id}: {name}状态不合法：{status}")
    missing = record.get("missing_clauses") or []
    missing_codes = {item["code"] if isinstance(item, dict) else str(item) for item in missing}
    if len(missing_codes) != len(missing):
        errors.append(f"{contract_id}: Ground Truth存在重复Missing标注")
    for item in missing:
        if isinstance(item, dict) and item.get("missing_type") not in VALID_MISSING_TYPES:
            errors.append(f"{contract_id}: Missing类型不合法：{item.get('missing_type')}")
    for code in missing_codes:
        standard = MISSING_TO_STANDARD.get(code)
        if standard and expectations.get(standard) != "MISSING":
            errors.append(f"{contract_id}: {code}与{standard}状态矛盾")
    for code, standard in MISSING_TO_STANDARD.items():
        if expectations.get(standard) == "MISSING" and code not in missing_codes:
            errors.append(f"{contract_id}: {standard}=MISSING但缺少{code}")
    if expectations.get("合同主体") == "PARTIAL_MATCH" and "MISSING_STANDARD_合同主体" in missing_codes:
        errors.append(f"{contract_id}: PARTIAL_MATCH主体不能计入MISSING")
    if elements.get("party_a") and elements.get("party_b") and expectations.get("合同主体") == "MISSING":
        errors.append(f"{contract_id}: 已有甲乙方名称时合同主体不能为MISSING")


def _validate_production_isolation(project_root: Path, errors: list[str]) -> None:
    guarded = [
        project_root / "backend" / "app" / "services" / "pipeline.py",
        project_root / "backend" / "app" / "parsers",
        project_root / "backend" / "app" / "ocr",
        project_root / "backend" / "app" / "vision",
        project_root / "backend" / "app" / "risk_engine",
        project_root / "backend" / "app" / "llm",
    ]
    for target in guarded:
        paths = [target] if target.is_file() else list(target.rglob("*.py")) if target.exists() else []
        for path in paths:
            source = path.read_text(encoding="utf-8").lower()
            if "ground_truth" in source or "evaluation/datasets" in source:
                errors.append(f"生产审核代码引用Ground Truth：{path.relative_to(project_root)}")


def validate_dataset(name: str, root: Path = DATASETS_ROOT, project_root: Path = ROOT) -> dict[str, Any]:
    manifest, records, base = read_dataset(name, root)
    errors: list[str] = []
    entries = manifest.get("contracts") or []
    expected_count = int(manifest.get("expected_count") or 0)
    if expected_count != 30 or len(entries) != expected_count or len(records) != expected_count:
        errors.append(f"数据集必须包含30份合同，当前manifest={len(entries)}、GT={len(records)}")
    ids = [str(record.get("contract_id") or "") for record in records]
    entry_ids = [str(entry.get("contract_id") or "") for entry in entries]
    if len(set(ids)) != len(ids):
        errors.append("合同ID不唯一")
    if len(set(entry_ids)) != len(entry_ids):
        errors.append("manifest合同ID不唯一")
    if set(ids) != set(entry_ids):
        errors.append("manifest与Ground Truth合同ID集合不一致")
    if len({entry.get("document") for entry in entries}) != len(entries):
        errors.append("manifest存在重复DOCX路径")
    if len({entry.get("ground_truth") for entry in entries}) != len(entries):
        errors.append("manifest存在重复Ground Truth路径")
    if any(not re.fullmatch(r"(?:PUR|SAL|SER|TEC|LEA)-00[1-6]", contract_id) for contract_id in ids):
        errors.append("合同ID不符合稳定编号规则")

    entry_by_id = {str(entry.get("contract_id")): entry for entry in entries}
    for record in records:
        contract_id = str(record.get("contract_id") or "")
        entry = entry_by_id.get(contract_id)
        if not entry:
            errors.append(f"{contract_id}: manifest缺少对应项")
            continue
        if entry.get("contract_type") != record.get("contract_type") or entry.get("risk_tier") != record.get(
            "risk_tier"
        ):
            errors.append(f"{contract_id}: manifest与Ground Truth元数据不一致")
        _validate_record(record, base, entry, errors)

    type_counts = Counter(record.get("contract_type") for record in records)
    tier_counts = Counter(record.get("risk_tier") for record in records)
    type_tier_counts = Counter((record.get("contract_type"), record.get("risk_tier")) for record in records)
    if any(type_counts[contract_type] != 6 for contract_type in VALID_CONTRACT_TYPES):
        errors.append(f"每种合同必须6份：{dict(type_counts)}")
    if any(type_tier_counts[(contract_type, tier)] != 2 for contract_type in VALID_CONTRACT_TYPES for tier in VALID_RISK_TIERS):
        errors.append("每种合同的LOW/MEDIUM/HIGH必须各2份")
    risk_counts = Counter(risk["canonical_type"] for record in records for risk in record.get("risks", []))
    for risk_type in PRIMARY_RISK_TYPES:
        if risk_counts[risk_type] < 3:
            errors.append(f"主要风险{risk_type}覆盖不足3份")
    _validate_production_isolation(project_root, errors)
    result = {
        "dataset": name,
        "valid": not errors,
        "contract_count": len(records),
        "type_distribution": dict(sorted(type_counts.items())),
        "tier_distribution": dict(sorted(tier_counts.items())),
        "risk_distribution": dict(sorted(risk_counts.items())),
        "errors": errors,
    }
    if errors:
        raise DatasetValidationError("\n".join(errors))
    return result
