"""Explicitly gated, two-tool QCC acceptance check using an isolated database.

No production contracts, MySQL, model endpoint or QCC relationship-detail tools are used.
"""

import argparse
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--confirm-live-query",
        action="store_true",
        help="Allow exactly two paid/quota QCC tool calls",
    )
    args = parser.parse_args()
    if not args.confirm_live_query:
        print(
            "Not executed. This check needs explicit --confirm-live-query and may consume QCC quota."
        )
        return 0
    sys.path.insert(0, str(ROOT / "backend"))
    password = secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory(prefix="contractmind-qcc-acceptance-") as temp:
        os.environ.update(
            {
                "DATABASE_URL": "sqlite:///" + (Path(temp) / "test.db").as_posix(),
                "DB_HOST": "",
                "DB_USER": "",
                "DB_PASSWORD": "",
                "DB_NAME": "",
                "STORAGE_ROOT": temp,
                "LLM_PROVIDER": "mock",
                "LLM_ALLOW_MOCK_FALLBACK": "false",
                "VISION_PROVIDER": "none",
                "OCR_PROVIDER": "none",
                "APP_ENV": "test",
                "JWT_SECRET_KEY": secrets.token_urlsafe(48),
                "DEMO_ADMIN_USERNAME": "acceptance",
                "DEMO_ADMIN_PASSWORD": password,
            }
        )
        from app.core.database import Base, SessionLocal, engine
        from app.main import app
        from app.models import Contract, ContractPage, ReviewTask, User
        from app.services.enterprise_lookup import QccClient
        from fastapi.testclient import TestClient
        from sqlalchemy import select

        assert engine.dialect.name == "sqlite" and str(Path(temp)) in str(
            engine.url
        ).replace("/", "\\")
        Base.metadata.create_all(engine)
        calls = []
        original_call = QccClient.call

        def guarded(self, tool, key):
            if len(calls) >= 2 or tool not in (
                "get_company_registration_info",
                "get_company_risk_scan",
            ):
                raise RuntimeError(
                    "Acceptance tool budget exhausted; no extra calls permitted"
                )
            calls.append(tool)
            return original_call(self, tool, key)

        QccClient.call = guarded
        try:
            with TestClient(app) as client:
                login = client.post(
                    "/api/v1/auth/login",
                    json={"username": "acceptance", "password": password},
                )
                assert login.status_code == 200
                client.headers["Authorization"] = (
                    "Bearer " + login.json()["access_token"]
                )
                with SessionLocal() as db:
                    owner = db.scalar(select(User).where(User.username == "acceptance"))
                    contract = Contract(
                        owner_id=owner.id,
                        name="企查查接口验收（隔离测试）",
                        original_filename="acceptance.txt",
                        stored_filename="acceptance.txt",
                        file_type="txt",
                        file_size=1,
                        sha256="0" * 64,
                        review_version=1,
                        status="COMPLETED",
                        risk_score=0,
                    )
                    db.add(contract)
                    db.flush()
                    cid = contract.id
                    db.add(
                        ContractPage(
                            contract_id=cid,
                            review_version=1,
                            page_number=1,
                            extraction_method="TEST",
                            normalized_text="甲方：企查查科技股份有限公司",
                        )
                    )
                    db.add(
                        ReviewTask(
                            contract_id=cid,
                            review_version=1,
                            status="SUCCESS",
                            provider="mock",
                            model="mock",
                        )
                    )
                    db.commit()
                url = f"/api/v1/contracts/{cid}/relationships"
                candidate = client.get(url).json()["parties"][0]
                payload = {
                    "party_id": candidate["id"],
                    "company_name": candidate["name"],
                    "consent": True,
                    "include_relations": False,
                    "verify_risk": False,
                }
                response = client.post(url + "/lookup?version=1", json=payload)
                if response.status_code != 200:
                    print(
                        json.dumps(
                            {
                                "passed": False,
                                "status": response.status_code,
                                "code": response.json().get("code"),
                                "tool_calls": calls,
                            },
                            ensure_ascii=False,
                        )
                    )
                    return 1
                data = response.json()
                assessment = data["companies"][0]["risk_assessment"]
                cached = client.post(url + "/lookup?version=1", json=payload)
                report = {
                    "passed": len(calls) == 2
                    and len(assessment["factors"]) > 0
                    and cached.json().get("cache_hit") is True,
                    "tool_call_count": len(calls),
                    "tools": calls,
                    "http_status": response.status_code,
                    "cache_reused": cached.json().get("cache_hit", False),
                    "company": candidate["name"],
                    "risk_factor_count": len(assessment["factors"]),
                    "checked_at": assessment["checked_at"],
                    "database": "isolated temporary SQLite",
                    "real_llm_calls": 0,
                }
                folder = ROOT / "docs" / "verification"
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "enterprise-live-acceptance.json").write_text(
                    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                # Public company data only; enables UI replay without another QCC request.
                (folder / "enterprise-live-ui-snapshot.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                print(json.dumps(report, ensure_ascii=False))
                return 0 if report["passed"] else 1
        finally:
            QccClient.call = original_call
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
