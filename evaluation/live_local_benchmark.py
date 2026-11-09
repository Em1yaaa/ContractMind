"""Explicitly authorized real local-provider benchmark; never writes production DB.

Prepare and freeze ground truth before inference. Reuse LLMService, production
prompts, evidence checks and HybridRiskEngine; publish model-only and hybrid
scores separately. Run artifacts contain synthetic test data, never API keys.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
os.environ["LLM_ALLOW_MOCK_FALLBACK"] = "false"

from app.core.config import get_settings
from app.core.database import Base, SessionLocal
from app.llm.factory import LLMFactory
from app.llm.prompts import GUARD, PROMPTS, VERSION
from app.llm.service import LLMCallRequest, LLMService
from app.models import RiskRule
from app.risk_engine.engine import HybridRiskEngine
from app.risk_engine.taxonomy import canonical_risk_type
from app.schemas.domain import Classification, ElementResult
from app.services.elements import FIELD_DEFINITIONS
from app.services.text import ClauseSplitter
from docx import Document
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from evaluation.dataset import read_dataset, validate_dataset
from evaluation.metrics import contract_type_family, risk_metrics
from evaluation.normalization import normalize_element

CORE = (
    "party_a",
    "party_b",
    "signing_date",
    "amount",
    "start_date",
    "end_date",
    "dispute_resolution",
)
TZ = timezone(timedelta(hours=8), "Asia/Shanghai")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


def compact(value):
    return re.sub(r"\s+", "", str(value or ""))


def document_text(path):
    doc = Document(path)
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        parts.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
    return "\n".join(parts)


def pages_for(text):
    return [
        SimpleNamespace(page_number=1, normalized_text=text, blocks=[], image_path=None)
    ]


def extra_case(cid, kind, title, risky=False):
    nda, employment, jurisdiction = (
        kind == "NDA",
        kind == "EMPLOYMENT",
        cid.startswith("JUR"),
    )
    a, b = (
        "清岚测试科技有限公司",
        ("测试员工甲（合成人物）" if employment else "和序测试服务有限公司"),
    )
    amount = "120000" if employment else ("0" if nda else "68000")
    deal = (
        "甲方聘用乙方从事软件测试工作，工作地点为本市；每月工资10000元，年度约定薪酬总额为120000元。"
        if employment
        else "双方为评估合作机会交换非公开技术资料，本协议不涉及交易价款，合同金额为零。"
        if nda
        else "甲方向乙方采购办公设备，双方按照书面规格交付并依据附件指标验收。"
    )
    confidential = (
        "乙方对甲方提供的所有信息永久保密，包括已经公开的信息及依法必须披露的信息，一概不设例外。"
        if nda and risky
        else "保密范围限于双方明确标识的非公开资料；已经公开、独立取得或依法披露的信息除外，期限由双方合理协商确定。"
    )
    liability = (
        "乙方对任何损失承担无限责任，赔偿责任不设上限。"
        if employment and risky
        else "双方按各自过错赔偿可证明的直接损失，普通违约的累计赔偿以本合同约定金额为限，法定例外除外。"
    )
    dispute = (
        "本合同争议只能提交甲方指定的境外法院处理，具体法院可由甲方单方指定，乙方不得就管辖提出异议。"
        if jurisdiction and risky
        else "因本合同发生争议，双方先行协商；协商不成，向合同履行地有管辖权的人民法院提起诉讼。"
    )
    text = "\n".join(
        [
            title,
            f"合同编号：{cid}",
            f"甲方：{a}",
            f"乙方：{b}",
            "签署日期：2026年10月1日",
            f"合同金额：人民币{amount}元",
            "履行开始日期：2026年11月1日",
            "履行结束日期：2027年10月31日",
            f"第一条 合同内容 {deal}",
            "第二条 履行安排 双方依约提供必要协作，调整合同内容应经双方书面同意。",
            "第三条 付款与验收 到期按约付款，验收依据双方书面确认的客观标准，不由一方主观决定。",
            f"第四条 保密安排 {confidential}",
            f"第五条 违约责任 {liability}",
            "第六条 合同解除 发生重大违约时，守约方应先书面通知并给予合理补救期限；解除后按实际履行情况结算。",
            f"第七条 争议解决 {dispute}",
            "第八条 不可抗力 受影响方应及时通知、举证并减轻损失，双方依法协商处理。",
            "甲方签章：________ 乙方签章：________",
        ]
    )
    fields = {
        "party_a": a,
        "party_b": b,
        "signing_date": "2026-10-01",
        "amount": {
            "raw": f"人民币{amount}元",
            "normalized": int(amount),
            "currency": "CNY",
        },
        "start_date": "2026-11-01",
        "end_date": "2027-10-31",
        "dispute_resolution": dispute,
    }
    risks = []
    if risky:
        code = (
            "OVERBROAD_CONFIDENTIALITY"
            if nda
            else "UNLIMITED_LIABILITY"
            if employment
            else "UNFAVORABLE_JURISDICTION"
        )
        evidence = confidential if nda else liability if employment else dispute
        risks.append({"risk_type": code, "canonical_type": code, "evidence": evidence})
    return {
        "contract_id": cid,
        "contract_type": kind,
        "elements": fields,
        "risks": risks,
        "text": text,
        "source": "pre-inference synthetic supplement; no real personal/business data",
    }


def prepare(out):
    frozen = out / "dataset.json"
    if frozen.exists():
        return json.loads(frozen.read_text(encoding="utf-8"))
    validate_dataset("contracts_v1")
    manifest, rows, base = read_dataset("contracts_v1")
    entries = {r["contract_id"]: r for r in manifest["contracts"]}
    dataset = []
    for row in rows:
        text = document_text(base / entries[row["contract_id"]]["document"])
        clauses = ClauseSplitter().split(pages_for(text))
        dispute = next(
            (c.clause_text for c in clauses if "争议解决" in c.clause_title), None
        )
        fields = {k: row["elements"].get(k) for k in CORE}
        fields["dispute_resolution"] = dispute
        dataset.append(
            {
                **row,
                "elements": fields,
                "text": text,
                "source": "contracts_v1; added dispute-resolution annotation before inference",
            }
        )
    dataset.extend(
        [
            extra_case("NDA-LIVE-001", "NDA", "合作资料保密协议"),
            extra_case("NDA-LIVE-002", "NDA", "技术资料保密协议", True),
            extra_case("EMP-LIVE-001", "EMPLOYMENT", "固定期限劳动合同"),
            extra_case("EMP-LIVE-002", "EMPLOYMENT", "测试岗位劳动合同", True),
            extra_case("JUR-LIVE-001", "PURCHASE", "办公设备采购合同"),
            extra_case("JUR-LIVE-002", "PURCHASE", "办公设备采购合同", True),
        ]
    )
    for row in dataset:
        assert all(k in row["elements"] for k in CORE)
        for risk in row["risks"]:
            assert compact(risk["evidence"]) in compact(row["text"])
    write(frozen, dataset)
    return dataset


class RecordingService(LLMService):
    def __init__(self, *args, disable_risk_thinking=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes = []
        self.disable_risk_thinking = disable_risk_thinking

    def call_many(self, requests, *, max_workers):
        if self.disable_risk_thinking:
            for request in requests:
                if request.name == "risk_analysis":
                    request.enable_thinking = False
        outcomes = super().call_many(requests, max_workers=max_workers)
        self.outcomes.extend(outcomes)
        return outcomes


def copy_rules():
    # SELECT only; model logs go into a separate SQLite artifact.
    with SessionLocal() as session:
        rows = session.scalars(select(RiskRule).where(RiskRule.enabled == True)).all()
        fields = (
            "code",
            "name",
            "category",
            "description",
            "default_level",
            "keywords",
            "regex_pattern",
            "suggestion_template",
            "applicable_contract_types",
            "enabled",
        )
        rules = [{k: getattr(row, k) for k in fields} for row in rows]
    if not rules:
        raise RuntimeError(
            "No enabled production risk rules; benchmark aborted rather than substituting rules."
        )
    return rules


def normalized(field, value):
    if field != "dispute_resolution":
        if isinstance(value, dict):
            value = dict(value)
            if value.get("normalized") is None:
                value.pop("normalized", None)
            # Numeric zero is an annotated amount, not an absent value.
            if field == "amount" and value.get("normalized") == 0:
                value["normalized"] = "0"
        return normalize_element(field, value)
    if isinstance(value, dict):
        value = value.get("raw", value.get("value", value.get("normalized")))
    if not value:
        return None
    text = compact(value)
    if "仲裁" in text:
        return "ARBITRATION"
    if any(word in text for word in ("法院", "诉讼")):
        return "LITIGATION"
    if "协商" in text:
        return "NEGOTIATION"
    return normalize_element(field, value)


def scores(dataset, records, risk_key="risks"):
    by_id = {r["contract_id"]: r for r in records}
    expected, actual = set(), set()
    correct = 0
    field_counts = {}
    classification = []
    for row in dataset:
        cid = row["contract_id"]
        pred = by_id.get(cid, {})
        hit = contract_type_family(pred.get("contract_type")) == contract_type_family(
            row["contract_type"]
        )
        correct += hit
        classification.append(
            {
                "contract_id": cid,
                "expected": row["contract_type"],
                "predicted": pred.get("contract_type"),
                "correct": hit,
            }
        )
        for field in CORE:
            ev = normalized(field, row["elements"].get(field))
            pv = normalized(field, pred.get("elements", {}).get(field))
            if ev is not None:
                expected.add((cid, field, ev))
            if pv is not None:
                actual.add((cid, field, pv))

    def prf(e, p):
        tp, fp, fn = len(e & p), len(p - e), len(e - p)
        return {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "support": len(e),
            "precision": float(Fraction(tp, tp + fp)) if tp + fp else 0,
            "recall": float(Fraction(tp, tp + fn)) if tp + fn else 0,
            "f1": float(Fraction(2 * tp, 2 * tp + fp + fn)) if 2 * tp + fp + fn else 0,
        }

    for field in CORE:
        field_counts[field] = prf(
            {x for x in expected if x[1] == field}, {x for x in actual if x[1] == field}
        )
    rp = [{**r, "risks": r.get(risk_key, [])} for r in records]
    risk = risk_metrics(dataset, rp)
    micro = risk["micro"]
    micro.update(
        prf(
            {
                (
                    r["contract_id"],
                    canonical_risk_type(x.get("canonical_type") or x.get("risk_type")),
                )
                for r in dataset
                for x in r["risks"]
            },
            {
                (
                    r["contract_id"],
                    canonical_risk_type(
                        x.get("canonical_type") or x.get("risk_type"),
                        x.get("risk_name", ""),
                    ),
                )
                for r in rp
                for x in r["risks"]
            },
        )
    )
    risk["per_type"] = [r for r in risk["per_type"] if r["support"] or r["fp"]]
    per_class = []
    for kind in sorted({contract_type_family(r["contract_type"]) for r in dataset}):
        items = [
            r for r in classification if contract_type_family(r["expected"]) == kind
        ]
        per_class.append(
            {
                "contract_type": kind,
                "correct": sum(r["correct"] for r in items),
                "total": len(items),
                "accuracy": sum(r["correct"] for r in items) / len(items),
            }
        )
    return {
        "classification": {
            "correct": correct,
            "total": len(dataset),
            "accuracy": correct / len(dataset),
            "per_contract": classification,
            "per_type": per_class,
        },
        "elements": {
            "normalized_micro": prf(expected, actual),
            "per_field": field_counts,
            "errors": [
                {"contract_id": cid, "field": f, "value": v, "kind": "FN"}
                for cid, f, v in sorted(expected - actual)
            ]
            + [
                {"contract_id": cid, "field": f, "value": v, "kind": "FP"}
                for cid, f, v in sorted(actual - expected)
            ],
        },
        "risks": risk,
    }


def summarize(out, dataset, records, meta):
    base = [r for r in dataset if r["source"].startswith("contracts_v1")]
    summary = {
        **meta,
        "metric_version": "live-core-v1-zero-amount-and-raw-fallback",
        "completed_contracts": len(records),
        "total_contracts": len(dataset),
        "metrics": scores(dataset, records),
        "hybrid_metrics": scores(dataset, records, "hybrid_risks"),
        "initial_model_metrics": scores(
            dataset,
            [
                {
                    **r,
                    "risks": [
                        item
                        for item in r["risks"]
                        if item.get("analysis_stage") != "risk_recheck"
                    ],
                }
                for r in records
            ],
        ),
        "recheck_task_calls": sum(
            c["task"] == "risk_recheck" for r in records for c in r["calls"]
        ),
        "original_30_metrics": scores(
            base,
            [
                r
                for r in records
                if r["contract_id"] in {x["contract_id"] for x in base}
            ],
        ),
        "failed_calls": sum(bool(c["error"]) for r in records for c in r["calls"]),
        "attempt_count": sum(len(c["attempts"]) for r in records for c in r["calls"]),
        "task_call_count": sum(len(r["calls"]) for r in records),
        "elapsed_contract_seconds": round(
            sum(r["duration_seconds"] for r in records), 3
        ),
        "complete": len(records) == len(dataset),
        "updated_at": datetime.now(TZ).isoformat(),
    }
    write(out / "summary.json", summary)
    write(out / "predictions.json", records)
    m = summary["metrics"]
    h = summary["hybrid_metrics"]
    lines = [
        "# 当前本地模型实时重测记录",
        "",
        f"模型：{meta['model']}；Provider：local；Mock：禁用。",
        f"开始时间：{meta['started_at']}；完成合同：{len(records)}/{len(dataset)}。",
        f"JSON模式：{meta.get('json_transport_mode', 'configured')}。",
        f"风险Thinking：{'评测进程关闭；正式配置未改' if meta.get('no_risk_thinking') else '沿用正式配置'}。",
        "本次为重新调用部署模型的文本任务评测，复用生产 Prompt、LLMService 和证据检查；不是历史结果重算，也不是包含 OCR/视觉/报表的端到端评测。",
        "",
        "| 指标 | 模型结果 | 模型＋现有规则结果 |",
        "|---|---:|---:|",
    ]
    for label, value, hybrid in [
        (
            "分类准确率",
            m["classification"]["accuracy"],
            h["classification"]["accuracy"],
        ),
        (
            "关键要素 normalized micro F1",
            m["elements"]["normalized_micro"]["f1"],
            h["elements"]["normalized_micro"]["f1"],
        ),
        (
            "风险精准率",
            m["risks"]["micro"]["precision"],
            h["risks"]["micro"]["precision"],
        ),
        ("风险召回率", m["risks"]["micro"]["recall"], h["risks"]["micro"]["recall"]),
        ("风险 micro F1", m["risks"]["micro"]["f1"], h["risks"]["micro"]["f1"]),
    ]:
        lines.append(f"| {label} | {value * 100:.6f}% | {hybrid * 100:.6f}% |")
    lines += [
        "",
        f"分类：{m['classification']['correct']}/{m['classification']['total']}。",
        f"要素计数：{m['elements']['normalized_micro']}。",
        f"风险计数：{m['risks']['micro']}。",
        f"失败任务调用：{summary['failed_calls']}；总任务调用：{summary['task_call_count']}。",
        "",
        "要素把甲方、乙方、签署日期、金额、履行开始日期、履行结束日期、争议解决方式作为7字段；错误值同时计FP和FN，缺失字段的臆造值计FP。",
        "日期、金额按现有归一化；争议解决方式只比较诉讼/仲裁/协商，不评价具体法院或机构；原文值与证据另存。",
        "评测归一化补充：零金额属于有效标注；模型未提供normalized_value时，使用raw原文值进行归一化。此规则在最终复算中统一应用于全部预测，未修改预测或标注。",
        "风险按合同ID＋风险类型去重。模型侧仅计Pydantic验证且证据在相应原文中存在的输出；混合侧额外使用现有规则与RiskMerger。",
        "原30份合成数据与历史训练/规则开发同源；6份补充样本及标注在调用前冻结，未独立专家盲审，不能表述为真实企业合同泛化准确率。",
        "正文、标注、规则快照、配置摘要、逐合同预测、逐调用错误和耗时均保存在同目录；不保存API密钥。",
        "",
        "## 各要素",
        "",
        "| 字段 | TP | FP | FN | F1 |",
        "|---|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {field} | {x['tp']} | {x['fp']} | {x['fn']} | {x['f1'] * 100:.4f}% |"
        for field, x in m["elements"]["per_field"].items()
    ]
    lines += [
        "",
        "## 各风险类型",
        "",
        "| 类型 | TP | FP | FN | P | R |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    lines += [
        f"| {x['risk_type']} | {x['tp']} | {x['fp']} | {x['fn']} | {x['precision'] * 100:.4f}% | {x['recall'] * 100:.4f}% |"
        for x in m["risks"]["per_type"]
    ]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument(
        "--score-only",
        action="store_true",
        help="Recompute saved predictions without model calls or production DB access",
    )
    parser.add_argument("--allow-real-llm", action="store_true")
    parser.add_argument(
        "--plain-json",
        action="store_true",
        help="Evaluation-only compatibility: omit response_format, retain JSON prompt/Pydantic validation",
    )
    parser.add_argument(
        "--no-risk-thinking",
        action="store_true",
        help="Explicit separate evaluation condition; never changes application configuration",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", args.run_id):
        raise ValueError("Invalid run id")
    out = ROOT / "evaluation" / "results" / args.run_id
    out.mkdir(parents=True, exist_ok=True)
    data = prepare(out)
    counts = Counter(
        canonical_risk_type(r.get("risk_type") or r.get("canonical_type"))
        for row in data
        for r in row["risks"]
    )
    print(
        json.dumps(
            {
                "contracts": len(data),
                "families": dict(
                    Counter(contract_type_family(r["contract_type"]) for r in data)
                ),
                "risk_types": dict(counts),
                "dispute_labeled": sum(
                    bool(r["elements"].get("dispute_resolution")) for r in data
                ),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    if args.prepare_only:
        return
    if args.score_only:
        meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
        assert (
            meta["dataset_sha256"]
            == hashlib.sha256((out / "dataset.json").read_bytes()).hexdigest()
        )
        records = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((out / "contracts").glob("*.json"))
        ]
        summary = summarize(out, data, records, meta)
        print(
            json.dumps(
                {
                    "complete": summary["complete"],
                    "completed": len(records),
                    "classification": summary["metrics"]["classification"]["accuracy"],
                    "elements": summary["metrics"]["elements"]["normalized_micro"],
                    "risks": summary["metrics"]["risks"]["micro"],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        return
    if not args.allow_real_llm:
        raise RuntimeError("Use --allow-real-llm for explicit inference")
    settings = get_settings()
    if settings.llm_provider != "local":
        raise RuntimeError("Current provider is not local; no model called")
    original_json_mode = settings.llm_supports_json
    if args.plain_json:
        settings = settings.model_copy(update={"llm_supports_json": False})
    rules_path = out / "rules.json"
    if not rules_path.exists():
        write(rules_path, copy_rules())
    rule_dicts = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = [SimpleNamespace(**r) for r in rule_dicts]
    metadata_path = out / "run.json"
    if metadata_path.exists():
        meta = json.loads(metadata_path.read_text(encoding="utf-8"))
        assert meta["model"] == settings.local_llm_model
        assert meta.get("plain_json", False) == args.plain_json
        assert meta.get("no_risk_thinking", False) == args.no_risk_thinking
    else:
        config_fields = [
            k
            for k in type(settings).model_fields
            if k.startswith("llm_") and k not in ("llm_allow_mock_fallback",)
        ]
        meta = {
            "started_at": datetime.now(TZ).isoformat(),
            "provider": "local",
            "model": settings.local_llm_model,
            "prompt_version": VERSION,
            "plain_json": args.plain_json,
            "original_llm_supports_json": original_json_mode,
            "no_risk_thinking": args.no_risk_thinking,
            "json_transport_mode": "local capability: JSON text + Pydantic; no response_format"
            if not settings.local_llm_supports_json
            else "local constrained JSON enabled",
            "mock_fallback": False,
            "dataset_sha256": hashlib.sha256(
                (out / "dataset.json").read_bytes()
            ).hexdigest(),
            "rules_sha256": hashlib.sha256(rules_path.read_bytes()).hexdigest(),
            "prompt_sha256": {
                name: hashlib.sha256((GUARD + PROMPTS[name]).encode()).hexdigest()
                for name in (
                    "contract_classification",
                    "element_extraction",
                    "risk_analysis",
                    "risk_recheck",
                )
            },
            "generation_settings": {k: getattr(settings, k) for k in config_fields},
            "local_supports_thinking": settings.local_llm_supports_thinking,
            "local_supports_json": settings.local_llm_supports_json,
            "local_risk_enable_thinking": settings.local_llm_risk_enable_thinking,
            "effective_risk_thinking": False
            if args.no_risk_thinking
            else settings.generation_options_for("risk_analysis", "local")[
                "enable_thinking"
            ],
            "scope": "fresh inference, synthetic text-only task benchmark; model and hybrid reported separately",
        }
        write(metadata_path, meta)
    engine = create_engine("sqlite:///" + (out / "isolated_llm_log.sqlite").as_posix())
    Base.metadata.create_all(engine)
    records = []
    for index, row in enumerate(data, 1):
        target = out / "contracts" / (row["contract_id"] + ".json")
        if target.exists():
            records.append(json.loads(target.read_text(encoding="utf-8")))
            continue
        cid, text = row["contract_id"], row["text"]
        print(f"[{index}/{len(data)}] {cid} started", flush=True)
        started = time.perf_counter()
        with Session(engine) as db:
            llm = RecordingService(
                db,
                provider=LLMFactory.create(settings),
                disable_risk_thinking=args.no_risk_thinking,
            )
            requests = [
                LLMCallRequest(
                    "contract_classification", {"text": text[:4500]}, Classification
                ),
                LLMCallRequest(
                    "element_extraction",
                    {"text": text, "field_definitions": FIELD_DEFINITIONS},
                    ElementResult,
                ),
            ]
            outcomes = llm.call_many(requests, max_workers=2)
            prediction = {
                "contract_id": cid,
                "contract_type": "OTHER",
                "elements": {},
                "risks": [],
                "hybrid_risks": [],
                "warnings": [],
            }
            result = outcomes[0].result
            if result is not None:
                prediction["classification"] = result.model_dump()
                if (
                    compact(result.evidence)
                    and compact(result.evidence) in compact(text)
                    and result.confidence >= 0.5
                ):
                    prediction["contract_type"] = result.contract_type
            result = outcomes[1].result
            prediction["element_outputs"] = result.model_dump() if result else None
            if result is not None:
                for e in result.elements:
                    if (
                        e.value is not None
                        and e.key in FIELD_DEFINITIONS
                        and compact(e.source_text)
                        and compact(e.source_text) in compact(text)
                        and compact(e.value) in compact(e.source_text)
                    ):
                        previous = prediction["elements"].get(e.key)
                        if previous is None or e.confidence > previous["confidence"]:
                            prediction["elements"][e.key] = {
                                "raw": e.value,
                                "normalized": e.normalized_value,
                                "source_text": e.source_text,
                                "confidence": e.confidence,
                            }
                    else:
                        prediction["warnings"].append(
                            "discarded_ungrounded_element:" + e.key
                        )
            pages = pages_for(text)
            clauses = ClauseSplitter().split(pages)
            hybrid, warnings, _ = HybridRiskEngine().analyze(
                clauses, pages, rules, prediction["contract_type"], llm
            )
            prediction["hybrid_risks"] = [r.model_dump() for r in hybrid]
            prediction["warnings"].extend(warnings)
            prediction["risk_outputs"] = []
            prediction["calls"] = []
            for outcome in llm.outcomes:
                if outcome.provider == "mock" or any(
                    r.provider == "mock" for r in outcome.records
                ):
                    raise RuntimeError("Mock result detected: benchmark aborted")
                prediction["calls"].append(
                    {
                        "task": outcome.request.name,
                        "batch_index": outcome.request.batch_index,
                        "error": outcome.error.code if outcome.error else None,
                        "error_message": outcome.error.message
                        if outcome.error
                        else None,
                        "attempts": [
                            {
                                "provider": r.provider,
                                "model": r.model,
                                "status": r.status,
                                "error_code": r.error_code,
                                "duration": r.duration,
                                "retry_count": r.retry_count,
                                "usage": r.usage,
                            }
                            for r in outcome.records
                        ],
                    }
                )
                if (
                    outcome.request.name in {"risk_analysis", "risk_recheck"}
                    and outcome.result is not None
                ):
                    batch_text = "\n".join(
                        c["clause_text"] for c in outcome.request.payload["clauses"]
                    )
                    for risk in outcome.result.risks:
                        item = risk.model_dump()
                        item["analysis_stage"] = outcome.request.name
                        item["evidence_grounded"] = bool(
                            compact(risk.evidence)
                        ) and compact(risk.evidence) in compact(batch_text)
                        prediction["risk_outputs"].append(item)
                        if item["evidence_grounded"]:
                            prediction["risks"].append(item)
            db.commit()
        prediction["duration_seconds"] = round(time.perf_counter() - started, 3)
        write(target, prediction)
        records.append(prediction)
        summary = summarize(out, data, records, meta)
        print(
            json.dumps(
                {
                    "done": index,
                    "id": cid,
                    "predicted": prediction["contract_type"],
                    "model_risks": len(prediction["risks"]),
                    "hybrid_risks": len(prediction["hybrid_risks"]),
                    "failed_calls": sum(bool(c["error"]) for c in prediction["calls"]),
                    "seconds": prediction["duration_seconds"],
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    summary = summarize(out, data, records, meta)
    print("COMPLETE " + str(out), flush=True)
    print(
        json.dumps(
            {
                "classification": summary["metrics"]["classification"]["accuracy"],
                "elements": summary["metrics"]["elements"]["normalized_micro"],
                "risks": summary["metrics"]["risks"]["micro"],
                "failed_calls": summary["failed_calls"],
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
