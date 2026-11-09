"""Run or aggregate an offline contract-review evaluation dataset."""

import argparse
import json
import os
import re
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import httpx
from app.core.config import get_settings

from evaluation.dataset import DATASETS_ROOT, read_dataset, validate_dataset
from evaluation.metrics import evaluate_dataset
from evaluation.reporting import write_json, write_report_bundle

ROOT = Path(__file__).resolve().parents[1]
RESULTS_ROOT = ROOT / "evaluation" / "results"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TERMINAL_TASK_STATES = {"SUCCESS", "FAILED"}


class RealLLMNotAllowed(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def review_duration(task: dict, fallback_started: float) -> float:
    try:
        started_at = datetime.fromisoformat(str(task["started_at"]).replace("Z", "+00:00"))
        finished_at = datetime.fromisoformat(str(task["finished_at"]).replace("Z", "+00:00"))
        return round(max(0.0, (finished_at - started_at).total_seconds()), 3)
    except (KeyError, TypeError, ValueError):
        return round(time.perf_counter() - fallback_started, 3)


def safe_run_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
        raise ValueError("run_id只能包含字母、数字、点、下划线和连字符")
    return value


def ensure_provider_allowed(
    status: dict,
    allow_real_llm: bool,
    dataset_size: int,
    emit: Callable[[str], None] = print,
) -> tuple[str, str]:
    llm = status.get("llm") or {}
    provider = str(llm.get("provider") or "unknown")
    model = str(llm.get("model") or "unknown")
    is_mock = bool(llm.get("mock")) or provider == "mock"
    if not is_mock and not allow_real_llm:
        raise RealLLMNotAllowed(
            "当前服务使用真实Provider；如确需运行，必须显式传入--allow-real-llm"
        )
    if not is_mock:
        emit("WARNING:")
        emit("Real LLM evaluation may incur API cost.")
        emit(f"Dataset: {dataset_size} contracts")
        emit(f"Provider: {provider}")
        emit(f"Model: {model}")
    return provider, model


def resume_action(existing: dict | None, retry_failed: bool) -> str:
    if not existing:
        return "START"
    status = str(existing.get("status") or "")
    if status == "SUCCESS":
        return "SKIP"
    if status in {"RUNNING", "PENDING", "INTERRUPTED"} and existing.get("contract_id_numeric"):
        return "RESUME"
    if status == "FAILED" and not retry_failed:
        return "SKIP"
    return "START"


def response_json(response: httpx.Response, action: str) -> dict:
    if response.status_code >= 400:
        detail = response.text[:500].replace("\n", " ")
        raise RuntimeError(f"{action}失败：HTTP {response.status_code} {detail}")
    value = response.json()
    if not isinstance(value, dict):
        raise TypeError(f"{action}返回格式错误")
    return value


def login(client: httpx.Client, username: str, password: str) -> None:
    payload = response_json(
        client.post("/api/v1/auth/login", json={"username": username, "password": password}),
        "登录",
    )
    client.headers["Authorization"] = "Bearer " + str(payload["access_token"])


def wait_for_review(
    client: httpx.Client,
    contract_id: int,
    timeout_seconds: float,
    poll_interval: float,
) -> dict:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        state = response_json(
            client.get(f"/api/v1/contracts/{contract_id}/review-status"), "读取审核状态"
        )
        task = state.get("task") or {}
        if task.get("status") in TERMINAL_TASK_STATES:
            return state
        time.sleep(poll_interval)
    raise TimeoutError(f"等待合同{contract_id}审核超过{timeout_seconds:g}秒")


def task_diagnostics(task: dict, warnings: list[str]) -> tuple[list[str], list[str]]:
    stage_results = (task.get("result_snapshot") or {}).get("stage_results") or {}
    degraded = sorted(
        name for name, result in stage_results.items() if isinstance(result, dict) and result.get("status") == "DEGRADED"
    )
    codes = []
    error_code = str(task.get("error_code") or "")
    if error_code.startswith("LLM_"):
        codes.append(error_code)
    stage_messages = [item.get("message") for item in stage_results.values() if isinstance(item, dict)]
    for value in [task.get("error_message"), *warnings, *stage_messages]:
        codes.extend(re.findall(r"LLM_[A-Z_]+", str(value or "")))
    return degraded, sorted(set(codes))


def build_prediction(detail: dict) -> dict:
    elements = {
        str(item["key"]): {"raw": item.get("value"), "normalized": item.get("normalized_value")}
        for item in detail.get("elements", [])
        if item.get("key") and item.get("value") is not None
    }
    risks = [
        {
            "canonical_type": item.get("risk_type"),
            "level": item.get("risk_level"),
            "evidence": item.get("evidence"),
            "clause": item.get("clause_number"),
        }
        for item in detail.get("risks", [])
    ]
    missing = [
        {"code": item.get("missing_code"), "missing_type": item.get("missing_type")}
        for item in detail.get("missing_clauses", [])
    ]
    standards = {
        str(item["standard_name"]): str(item["status"])
        for item in detail.get("clause_comparisons", [])
        if item.get("standard_name")
    }
    return {
        "contract_type": detail.get("contract_type"),
        "elements": elements,
        "risks": risks,
        "missing_clauses": missing,
        "standard_clause_expectations": standards,
    }


def complete_record(client: httpx.Client, record: dict, state: dict, started: float) -> dict:
    task = state.get("task") or {}
    contract_id = int(record["contract_id_numeric"])
    warnings = list(state.get("warnings") or [])
    degraded, llm_errors = task_diagnostics(task, warnings)
    record.update(
        {
            "review_task_id": task.get("id", record.get("review_task_id")),
            "provider": task.get("provider", record.get("provider")),
            "model": task.get("model", record.get("model")),
            "completed_at": utc_now(),
            "duration_seconds": review_duration(task, started),
            "degraded_stages": degraded,
            "llm_errors": llm_errors,
        }
    )
    if task.get("status") != "SUCCESS":
        record.update(
            {
                "status": "FAILED",
                "error": {
                    "code": task.get("error_code"),
                    "message": task.get("error_message") or "审核失败",
                },
            }
        )
        return record
    detail = response_json(client.get(f"/api/v1/contracts/{contract_id}"), "读取审核结果")
    record.update({"status": "SUCCESS", "prediction": build_prediction(detail), "error": None})
    return record


def read_result(path: Path) -> dict | None:
    if not path.is_file():
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    return value if isinstance(value, dict) else None


def selected_ids(values: list[str] | None) -> set[str]:
    return {item.strip() for value in values or [] for item in value.split(",") if item.strip()}


def run_api(args: argparse.Namespace, manifest: dict, truth: list[dict], base: Path) -> tuple[Path, list[dict]]:
    settings = get_settings()
    username = (
        args.username
        or os.getenv("EVALUATION_USERNAME")
        or os.getenv("DEMO_ADMIN_USERNAME")
        or settings.demo_admin_username
    )
    password = os.getenv("EVALUATION_PASSWORD") or os.getenv("DEMO_ADMIN_PASSWORD") or settings.demo_admin_password
    if not username or not password:
        raise RuntimeError("API模式需要EVALUATION_USERNAME和EVALUATION_PASSWORD环境变量")
    run_id = safe_run_id(args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    run_dir = RESULTS_ROOT / run_id
    contracts_dir = run_dir / "contracts"
    contracts_dir.mkdir(parents=True, exist_ok=True)
    only = selected_ids(args.only)
    known_ids = {str(row["contract_id"]) for row in truth}
    if unknown_ids := only - known_ids:
        raise ValueError(f"--only包含未知合同ID：{', '.join(sorted(unknown_ids))}")
    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=30) as client:
        login(client, username, password)
        status = response_json(client.get("/api/v1/system/status"), "读取系统状态")
        provider, model = ensure_provider_allowed(status, args.allow_real_llm, len(truth))
        existing_metadata = read_result(run_dir / "run.json")
        if existing_metadata and existing_metadata.get("dataset") != manifest["dataset_id"]:
            raise RuntimeError("同一run-id不能用于不同数据集")
        if (
            existing_metadata
            and any(contracts_dir.glob("*.json"))
            and (existing_metadata.get("provider"), existing_metadata.get("model")) != (provider, model)
        ):
            raise RuntimeError("已有结果的Provider/Model与当前服务不一致，请使用新的run-id")
        write_json(
            run_dir / "run.json",
            {
                "run_id": run_id,
                "dataset": manifest["dataset_id"],
                "mode": "api",
                "provider": provider,
                "model": model,
                "created_at": (existing_metadata or {}).get("created_at") or utc_now(),
            },
        )
        entry_by_id = {entry["contract_id"]: entry for entry in manifest["contracts"]}
        for index, ground_truth in enumerate(truth, 1):
            contract_key = ground_truth["contract_id"]
            if only and contract_key not in only:
                continue
            result_path = contracts_dir / f"{contract_key}.json"
            existing = read_result(result_path)
            action = resume_action(existing, args.retry_failed)
            if action == "SKIP":
                print(f"[{index:02}/{len(truth)}] {contract_key}: 已完成或已记录失败，跳过")
                continue
            started = time.perf_counter()
            record = existing or {
                "contract_id": contract_key,
                "review_task_id": None,
                "provider": provider,
                "model": model,
                "started_at": utc_now(),
                "completed_at": None,
                "duration_seconds": None,
                "degraded_stages": [],
                "llm_errors": [],
                "prediction": None,
            }
            try:
                if action == "RESUME":
                    print(f"[{index:02}/{len(truth)}] {contract_key}: 继续等待已有任务")
                    state = wait_for_review(
                        client, int(record["contract_id_numeric"]), args.task_timeout, args.poll_interval
                    )
                else:
                    record.update({"status": "RUNNING", "started_at": utc_now(), "completed_at": None})
                    write_json(result_path, record)
                    document = base / entry_by_id[contract_key]["document"]
                    with document.open("rb") as stream:
                        uploaded = response_json(
                            client.post(
                                "/api/v1/contracts/upload",
                                files={"file": (document.name, stream, DOCX_MIME)},
                            ),
                            "上传合同",
                        )
                    record["contract_id_numeric"] = int(uploaded["id"])
                    review = response_json(
                        client.post(f"/api/v1/contracts/{uploaded['id']}/review"), "创建审核任务"
                    )
                    record["review_task_id"] = review.get("id")
                    write_json(result_path, record)
                    print(f"[{index:02}/{len(truth)}] {contract_key}: 审核中")
                    state = wait_for_review(
                        client, int(uploaded["id"]), args.task_timeout, args.poll_interval
                    )
                complete_record(client, record, state, started)
            except KeyboardInterrupt:
                record.update({"status": "INTERRUPTED", "completed_at": utc_now()})
                write_json(result_path, record)
                print(f"\n{contract_key}已保存中断状态，下次运行会继续检查已有任务。", file=sys.stderr)
                raise
            # A batch runner must persist any per-contract failure so the next run can
            # resume or retry it instead of losing all progress.
            except Exception as exc:  # noqa: BLE001
                record.update(
                    {
                        "status": "FAILED",
                        "completed_at": utc_now(),
                        "duration_seconds": round(time.perf_counter() - started, 3),
                        "error": {"code": type(exc).__name__, "message": str(exc)[:500]},
                    }
                )
            write_json(result_path, record)
            print(f"[{index:02}/{len(truth)}] {contract_key}: {record['status']}")
    return run_dir, load_contract_results(run_dir)


def load_contract_results(run_dir: Path) -> list[dict]:
    contracts_dir = run_dir / "contracts"
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(contracts_dir.glob("*.json"))
        if path.is_file()
    ]


def existing_run(run_id: str | None) -> Path:
    if run_id:
        path = RESULTS_ROOT / safe_run_id(run_id)
        if not path.is_dir():
            raise RuntimeError(f"评测运行不存在：{run_id}")
        return path
    candidates = sorted(path for path in RESULTS_ROOT.glob("*") if path.is_dir() and (path / "contracts").is_dir())
    if not candidates:
        raise RuntimeError("没有可聚合的既有结果；请传--run-id或先执行API模式")
    return candidates[-1]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="合同审核离线数据集评测")
    parser.add_argument("--dataset", default="contracts_v1")
    parser.add_argument("--mode", choices=["existing-results", "api"], default="existing-results")
    parser.add_argument("--run-id")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--username")
    parser.add_argument("--allow-real-llm", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--only", action="append", help="仅运行指定ID，可重复或用逗号分隔")
    parser.add_argument("--task-timeout", type=float, default=1800)
    parser.add_argument("--poll-interval", type=float, default=1.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    validation = validate_dataset(args.dataset, DATASETS_ROOT, ROOT)
    manifest, truth, base = read_dataset(args.dataset)
    print(json.dumps(validation, ensure_ascii=False, indent=2))
    if args.mode == "api":
        run_dir, results = run_api(args, manifest, truth, base)
    else:
        run_dir = existing_run(args.run_id)
        run_metadata = read_result(run_dir / "run.json")
        if run_metadata and run_metadata.get("dataset") != manifest["dataset_id"]:
            raise RuntimeError("评测结果的数据集与--dataset不一致")
        results = load_contract_results(run_dir)
    metrics = evaluate_dataset(truth, results)
    summary = write_report_bundle(run_dir, manifest, truth, results, metrics)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"报告目录：{run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
