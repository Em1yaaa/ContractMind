"""API end-to-end verification. Mock only; never spends model API credits."""

import argparse
import json
import time
from pathlib import Path

import httpx

from app.core.config import ROOT, get_settings


def run(client, *, scan: bool = True, all_formats: bool = False) -> dict:
    config = get_settings()
    login = client.post(
        "/api/v1/auth/login",
        json={"username": config.demo_admin_username, "password": config.demo_admin_password},
    )
    assert login.status_code == 200, login.text
    client.headers.update({"Authorization": "Bearer " + login.json()["access_token"]})
    status = client.get("/api/v1/system/status").json()
    assert status["llm"]["provider"] == "mock", "Smoke tests require Mock mode; refusing real API usage"
    assert status["vision"]["provider"] == "none", "Smoke tests require VISION_PROVIDER=none"
    results = []
    inputs = [
        ("purchase_risk.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("electronic_purchase_risk.pdf", "application/pdf"),
    ]
    if scan:
        inputs.append(("scanned_purchase_risk.pdf", "application/pdf"))
    if all_formats:
        inputs.extend(
            [
                ("scanned_purchase_risk.png", "image/png"),
                ("scanned_purchase_risk.jpg", "image/jpeg"),
                ("mixed_contract.pdf", "application/pdf"),
            ]
        )
    for filename, mime in inputs:
        with (ROOT / "demo_data" / filename).open("rb") as stream:
            uploaded = client.post("/api/v1/contracts/upload", files={"file": (filename, stream, mime)})
        assert uploaded.status_code == 201, uploaded.text
        contract_id = uploaded.json()["id"]
        started = time.perf_counter()
        reviewed = client.post(f"/api/v1/contracts/{contract_id}/review")
        assert reviewed.status_code == 202, reviewed.text
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            state = client.get(f"/api/v1/contracts/{contract_id}/review-status").json()
            if state["task"]["status"] in {"SUCCESS", "FAILED"}:
                break
            time.sleep(0.25)
        assert state["task"]["status"] == "SUCCESS", state
        result = client.get(f"/api/v1/contracts/{contract_id}").json()
        assert result["contract_type"] == "PURCHASE", result["classification"]
        assert len(result["risks"]) >= 3, result["risks"]
        assert result["risk_score"] > 0 and result["clause_comparisons"] and result["summary"]
        elements = {e["key"]: e["value"] for e in result["elements"]}
        assert elements["party_a"] and elements["party_b"] and elements["amount"], elements
        html = client.get(f"/api/v1/contracts/{contract_id}/report/html")
        pdf = client.get(f"/api/v1/contracts/{contract_id}/report/pdf")
        assert html.status_code == 200 and "审核报告" in html.text
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        output = config.storage_root / "temp" / "smoke"
        output.mkdir(parents=True, exist_ok=True)
        (output / (Path(filename).stem + ".html")).write_text(html.text, encoding="utf-8")
        (output / (Path(filename).stem + "-report.pdf")).write_bytes(pdf.content)
        if filename.startswith("scanned"):
            assert any(p["extraction_method"].startswith("OCR_") and p["blocks"] for p in result["pages"])
            assert any(v["finding_type"] == "SEAL" for v in result["visual_findings"]), result[
                "visual_findings"
            ]
            assert any(v["finding_type"] == "SIGNATURE" for v in result["visual_findings"])
        session = client.post(f"/api/v1/contracts/{contract_id}/chat/sessions").json()
        first = client.post(
            f"/api/v1/chat/sessions/{session['id']}/messages", json={"content": "解释一下无限责任风险"}
        )
        assert first.status_code == 201, first.text
        second = client.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"content": "把违约责任上限改为合同金额的20%"},
        )
        assert second.status_code == 201 and "20%" in second.json()["revision"]["suggested_clause"], (
            second.text
        )
        feedback = client.post(
            f"/api/v1/risks/{result['risks'][0]['id']}/feedback",
            json={"is_correct": True, "comment": "API smoke synthetic check"},
        )
        assert feedback.status_code == 200, feedback.text
        results.append(
            {
                "file": filename,
                "contract_id": contract_id,
                "type": result["contract_type"],
                "elements": len([e for e in result["elements"] if e["value"]]),
                "risks": len(result["risks"]),
                "score": result["risk_score"],
                "comparisons": len(result["clause_comparisons"]),
                "visual_findings": len(result["visual_findings"]),
                "duration": round(time.perf_counter() - started, 2),
                "warnings": result["warnings"],
            }
        )
    assert client.get("/api/v1/feedback/export/jsonl").status_code == 200
    return {
        "mode": "mock",
        "database": status["database"]["engine"],
        "api_smoke": "passed",
        "contracts": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url")
    parser.add_argument("--skip-scan", action="store_true")
    parser.add_argument("--all-formats", action="store_true")
    parser.add_argument("--output", default="docs/verification/api_smoke.json")
    args = parser.parse_args()
    if args.base_url:
        with httpx.Client(base_url=args.base_url, timeout=180) as client:
            result = run(client, scan=not args.skip_scan, all_formats=args.all_formats)
    else:
        from fastapi.testclient import TestClient

        from app.main import app

        with TestClient(app) as client:
            result = run(client, scan=not args.skip_scan, all_formats=args.all_formats)
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
