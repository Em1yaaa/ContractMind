"""Verify the final application filter using saved real outputs, with HTTP blocked.

This is deterministic replay, NOT a new model evaluation. Every initial request
must match a hash from the completed real run; unexpected calls fail validation.
"""

import argparse
import hashlib
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import httpx
from app.llm.base import BaseLLMProvider, LLMResponse, ModelCapabilities
from app.llm.service import LLMService
from app.risk_engine.engine import HybridRiskEngine
from app.risk_engine.taxonomy import canonical_risk_type
from app.services.text import ClauseSplitter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from evaluation.live_local_benchmark import (
    Base,
    compact,
    pages_for,
    write,
)
from evaluation.metrics import risk_metrics


def kinds(items):
    return {
        canonical_risk_type(
            x.get("canonical_type") or x.get("risk_type"), x.get("risk_name", "")
        )
        for x in items
    }


class ReplayProvider(BaseLLMProvider):
    name = "mock"
    model = "saved-real-output-replay-not-inference"
    capabilities = ModelCapabilities(supports_streaming=False)

    def __init__(self, row, expected):
        self.row, self.expected = row, expected
        self.errors = []
        self.calls = 0

    def chat(self, messages, *, json_mode=False):
        request = json.loads(
            next(m["content"] for m in messages if m["role"] == "user")
        )
        if request["task"] != "risk_analysis":
            self.errors.append("unexpected task: " + request["task"])
            raise AssertionError(self.errors[-1])
        payload = request["data"]
        digest = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()
        if self.expected[digest] <= 0:
            self.errors.append("input hash not in frozen real run")
            raise AssertionError(self.errors[-1])
        self.expected[digest] -= 1
        self.calls += 1
        text = compact("\n".join(c["clause_text"] for c in payload["clauses"]))
        numbers = {c["clause_number"] for c in payload["clauses"]}
        items = [
            r
            for r in self.row.get("risk_outputs", self.row["risks"])
            if r.get("analysis_stage") != "risk_recheck"
            and r["clause_number"] in numbers
            and compact(r["evidence"]) in text
        ]
        return LLMResponse(
            json.dumps({"risks": items}, ensure_ascii=False), {"replay": True}
        )

    def health_check(self):
        return {"mock": True, "detail": "No network: frozen real-output replay"}


def replay(source, rules, target):
    truth = json.loads((source / "dataset.json").read_text(encoding="utf-8"))
    predictions = json.loads((source / "predictions.json").read_text(encoding="utf-8"))
    old = {r["contract_id"]: r for r in predictions}
    with sqlite3.connect(source / "isolated_llm_log.sqlite") as db:
        hashes = Counter(
            r[0]
            for r in db.execute(
                "SELECT input_hash FROM llm_call_logs WHERE prompt_name='risk_analysis' AND status='SUCCESS'"
            )
        )
    assert sum(hashes.values()) > 0
    expected_count = sum(hashes.values())
    target.mkdir(parents=True, exist_ok=True)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    results = []
    calls = 0
    for row in truth:
        original = old[row["contract_id"]]
        provider = ReplayProvider(original, hashes)
        with Session(engine) as db:
            llm = LLMService(db, provider=provider)
            pages = pages_for(row["text"])
            found, warnings, _ = HybridRiskEngine().analyze(
                ClauseSplitter().split(pages),
                pages,
                rules,
                original.get("contract_type", row["contract_type"]),
                llm,
            )
            assert not provider.errors, provider.errors
            assert not warnings, warnings
            result = {
                "contract_id": row["contract_id"],
                "risks": [r.model_dump() for r in found],
            }
            assert kinds(result["risks"]) == kinds(original["hybrid_risks"]), row[
                "contract_id"
            ]
            results.append(result)
            calls += provider.calls
    assert all(value == 0 for value in hashes.values()) and calls == expected_count
    result = {
        "scope": "deterministic saved-real-output replay; NOT fresh inference",
        "contracts": len(truth),
        "all_initial_input_hashes_verified": True,
        "initial_requests_replayed": calls,
        "unexpected_recheck_requests": 0,
        "same_displayed_risk_type_sets_as_real_run": True,
        "real_network_calls": 0,
        "metrics": risk_metrics(truth, results),
    }
    write(target / "verification.json", result)
    return result


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()

    def blocked(*args, **kwargs):
        raise AssertionError("Replay must never use HTTP")

    httpx.HTTPTransport.handle_request = blocked
    root = ROOT / "evaluation/results"
    rules = [
        SimpleNamespace(**r)
        for r in json.loads(
            (root / "local-live-20261103-recall-final/rules.json").read_text(
                encoding="utf-8"
            )
        )
    ]
    for name in ("local-live-20261103-recall-final", "local-recall-controls-20261103"):
        result = replay(root / name, rules, root / name / "deployment_replay")
        print(
            json.dumps(
                {k: v for k, v in result.items() if k != "metrics"}, ensure_ascii=False
            )
        )


if __name__ == "__main__":
    main()
