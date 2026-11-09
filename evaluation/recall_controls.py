"""Fresh synthetic positive/negative risk controls, separate from the 36-contract regression.

This is a risk-task check with a supplied contract type, not an independent
expert-labelled business benchmark. No production database writes or Mock fallback.
"""

import argparse
import hashlib
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.risk_engine.engine import HybridRiskEngine
from app.services.text import ClauseSplitter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from evaluation.live_local_benchmark import (
    TZ,
    Base,
    LLMFactory,
    RecordingService,
    compact,
    get_settings,
    pages_for,
    write,
)
from evaluation.metrics import risk_metrics

PAIRS = [
    (
        "UNLIMITED_LIABILITY",
        "无论损失大小，乙方赔偿金额不设任何限额。",
        "除依法不得限制的责任外，乙方赔偿总额以本合同总价为限。",
    ),
    (
        "ASYMMETRIC_LIABILITY",
        "甲方发生违约无须赔偿，乙方违约应赔付双方遭受的全部损失。",
        "甲乙双方均按自身过错赔偿可证明的直接损失。",
    ),
    (
        "UNILATERAL_TERMINATION",
        "委托人无需说明事由即可终止合作，已完成工作的费用不予结算。",
        "承包人构成重大违约且催告后仍未补救时，委托人才可解除合同，并结清已履行费用。",
    ),
    (
        "UNILATERAL_MODIFICATION",
        "甲方有权自行调低单价，乙方必须照办且不得拒绝。",
        "单价或交付内容的变更须双方书面签署，任一方均不得自行更改。",
    ),
    (
        "SUBJECTIVE_ACCEPTANCE",
        "交付是否合格完全取决于采购方个人认可，不适用任何客观验收指标。",
        "依双方签署的技术清单逐项验收，不以采购方个人满意程度作为标准。",
    ),
    (
        "LONG_PAYMENT_TERM",
        "完成验收并交齐发票后，买方可在240个自然日内付款。",
        "完成验收并交齐发票后，买方在15个工作日内付款。",
    ),
    (
        "EXCESSIVE_LIQUIDATED_DAMAGES",
        "供应商违约时，须另行支付相当于合同总额60%的违约金，无论实际损失多少。",
        "违约金按实际损失与过错协商确定，不预设固定比例。",
    ),
    (
        "OVERBROAD_IP_OWNERSHIP",
        "供应商在承接本项目前已经拥有的工具和技术专利，也须无偿转至买方名下。",
        "买方仅取得本次交付物的约定使用许可，供应商原有专利及工具仍属供应商。",
    ),
    (
        "OVERBROAD_CONFIDENTIALITY",
        "相关资料即使已进入公知领域，接收人仍负有永久保密义务；依法向监管机关披露亦被禁止。",
        "仅对未公开的商业秘密保密，信息公开或依法披露时不受保密限制。",
    ),
    (
        "UNFAVORABLE_JURISDICTION",
        "履行争议交由甲方指定的境外法院审理，甲方可随时另选机构，乙方不得反对。",
        "争议由合同实际履行地有管辖权的人民法院处理，双方均可依法主张权利。",
    ),
]


def prepare(out):
    path = out / "dataset.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    samples = [
        (kind, text, positive)
        for kind, yes, no in PAIRS
        for text, positive in ((yes, True), (no, False))
    ]
    random.Random(20261103).shuffle(samples)
    records = []
    for index, (kind, text, positive) in enumerate(samples, 1):
        cid = f"CTRL-{index:03d}"
        body = "\n".join(
            [
                "办公设备采购合同",
                "甲方：清岚验证采购有限公司",
                "乙方：和序验证供货有限公司",
                "合同金额：人民币100000元",
                "第一条 供货 双方按书面清单交付办公设备。",
                "第二条 具体约定 " + text,
                "第三条 通知 双方通过已确认的联系地址送达书面通知。",
            ]
        )
        records.append(
            {
                "contract_id": cid,
                "contract_type": "PURCHASE",
                "text": body,
                "risks": [{"canonical_type": kind, "evidence": text}]
                if positive
                else [],
                "positive": positive,
                "target_type": kind,
            }
        )
    write(path, records)
    return records


def report(out, truth, records, meta):
    metrics = risk_metrics(truth, records)
    hybrid = risk_metrics(truth, [{**r, "risks": r["hybrid_risks"]} for r in records])
    summary = {
        **meta,
        "complete": len(records) == len(truth),
        "completed": len(records),
        "contracts": len(truth),
        "model": metrics,
        "hybrid": hybrid,
        "failed_tasks": sum(bool(c["error"]) for r in records for c in r["calls"]),
        "elapsed_seconds": round(sum(r["duration_seconds"] for r in records), 3),
    }
    write(out / "summary.json", summary)
    write(out / "predictions.json", records)
    lines = [
        "# 新增风险正反对照验证",
        "",
        "20份新构造文本用例，10个正例、10个保护性反例，给定采购合同类型，仅评价风险任务。",
        "本组在本轮实现完成后、调用模型前冻结；未经过独立法务盲审，规模很小，不能作为真实业务准确率。",
        f"完成：{len(records)}/{len(truth)}；模型：{meta['model_id']}。",
        "",
        "| 指标 | 模型 | 模型＋规则 |",
        "|---|---:|---:|",
    ]
    for key, label in (("precision", "精准率"), ("recall", "召回率"), ("f1", "F1")):
        lines.append(
            f"| {label} | {metrics['micro'][key] * 100:.4f}% | {hybrid['micro'][key] * 100:.4f}% |"
        )
    lines += [
        "",
        f"模型计数：{metrics['micro']}。",
        f"混合计数：{hybrid['micro']}。",
        f"失败任务：{summary['failed_tasks']}。",
    ]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--allow-real-llm", action="store_true")
    parser.add_argument("--run-id", default="local-recall-controls-20261103")
    parser.add_argument("--reference-run", default="local-live-20261103-recall-final")
    args = parser.parse_args()
    if not all(
        re.fullmatch(r"[A-Za-z0-9_.-]+", value)
        for value in (args.run_id, args.reference_run)
    ):
        raise ValueError("Invalid run ID")
    out = ROOT / "evaluation/results" / args.run_id
    out.mkdir(parents=True, exist_ok=True)
    truth = prepare(out)
    print(
        json.dumps(
            {
                "controls": len(truth),
                "positive": sum(r["positive"] for r in truth),
                "negative": sum(not r["positive"] for r in truth),
            }
        ),
        flush=True,
    )
    if args.prepare_only:
        return
    if not args.allow_real_llm:
        raise RuntimeError("Explicit --allow-real-llm is required")
    settings = get_settings()
    if settings.llm_provider != "local":
        raise RuntimeError("Only local Provider is allowed")
    original = ROOT / "evaluation/results" / args.reference_run
    frozen = json.loads((original / "source_hashes.json").read_text(encoding="utf-8"))
    for name, digest in frozen.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, (
            "Source changed after final regression freeze"
        )
    rules = [
        SimpleNamespace(**r)
        for r in json.loads((original / "rules.json").read_text(encoding="utf-8"))
    ]
    meta = {
        "started_at": datetime.now(TZ).isoformat(),
        "model_id": settings.local_llm_model,
        "dataset_sha256": hashlib.sha256(
            (out / "dataset.json").read_bytes()
        ).hexdigest(),
        "scope": "synthetic risk-only controls; supplied contract type",
        "reference_run": args.reference_run,
    }
    if (out / "run.json").exists():
        previous = json.loads((out / "run.json").read_text(encoding="utf-8"))
        assert previous["model_id"] == meta["model_id"]
        assert previous["dataset_sha256"] == meta["dataset_sha256"]
        meta = previous
    else:
        write(out / "run.json", meta)
    engine = create_engine("sqlite:///" + (out / "isolated_llm_log.sqlite").as_posix())
    Base.metadata.create_all(engine)
    records = []
    for index, row in enumerate(truth, 1):
        target = out / "contracts" / (row["contract_id"] + ".json")
        if target.exists():
            records.append(json.loads(target.read_text(encoding="utf-8")))
            continue
        started = time.perf_counter()
        with Session(engine) as db:
            llm = RecordingService(db, provider=LLMFactory.create(settings))
            pages = pages_for(row["text"])
            hybrid, warnings, _ = HybridRiskEngine().analyze(
                ClauseSplitter().split(pages), pages, rules, "PURCHASE", llm
            )
            pred = {
                "contract_id": row["contract_id"],
                "risks": [],
                "hybrid_risks": [r.model_dump() for r in hybrid],
                "warnings": warnings,
                "calls": [],
            }
            for outcome in llm.outcomes:
                assert all(r.provider == "local" for r in outcome.records)
                pred["calls"].append(
                    {
                        "task": outcome.request.name,
                        "error": outcome.error.code if outcome.error else None,
                    }
                )
                if outcome.result is not None:
                    body = "\n".join(
                        c["clause_text"] for c in outcome.request.payload["clauses"]
                    )
                    pred["risks"].extend(
                        {**r.model_dump(), "analysis_stage": outcome.request.name}
                        for r in outcome.result.risks
                        if compact(r.evidence) and compact(r.evidence) in compact(body)
                    )
            db.commit()
        pred["duration_seconds"] = round(time.perf_counter() - started, 3)
        records.append(pred)
        write(target, pred)
        report(out, truth, records, meta)
        print(
            json.dumps(
                {
                    "completed": index,
                    "id": row["contract_id"],
                    "model_findings": len(pred["risks"]),
                    "hybrid_findings": len(pred["hybrid_risks"]),
                    "seconds": pred["duration_seconds"],
                }
            ),
            flush=True,
        )
    report(out, truth, records, meta)
    print("COMPLETE " + str(out), flush=True)


if __name__ == "__main__":
    main()
