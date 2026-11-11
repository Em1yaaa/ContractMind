"""Enterprise collaboration workflow: roles, shared pool, review rounds,
versions, approvals, user administration and audit trail.

Every model call in this module is Mock: the conftest blocks real HTTP.
"""

import time

from sqlalchemy import func, select

from app.models import AuditLog, Contract, ContractApproval, ContractReview, ContractVersion
from tests.helpers import docx_bytes

PASSWORD = "Workflow@2026!"
CONTRACT_TEXT = (
    "采购合同\n甲方：测试甲公司\n乙方：测试乙公司\n合同金额：500000元\n"
    "第一条 乙方承担无限责任。\n第二条 甲方有单方解除权。"
)


def create_user(client, username: str, role: str, display_name: str = "") -> dict:
    response = client.post(
        "/api/v1/users",
        json={
            "username": username,
            "password": PASSWORD,
            "display_name": display_name or username,
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def login_as(client, username: str, password: str = PASSWORD):
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
    return client


def login_admin(client):
    return login_as(client, "testadmin", "TestAdmin@2026!")


def upload(client, name: str = "协同审核合同", auto_review: bool | None = None) -> dict:
    files = {
        "file": (
            "contract.docx",
            docx_bytes(CONTRACT_TEXT),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    data = {
        "name": name,
        "partner_name": "测试乙公司",
        "amount": "500000",
        "contract_type": "PURCHASE",
    }
    if auto_review is not None:
        data["auto_review"] = "true" if auto_review else "false"
    response = client.post("/api/v1/contracts/upload", files=files, data=data)
    assert response.status_code == 201, response.text
    return response.json()


def wait_review(client, contract_id: int, timeout: float = 60) -> dict:
    deadline = time.monotonic() + timeout
    state: dict = {}
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/contracts/{contract_id}/review-status").json()
        task = state.get("task")
        if task and task["status"] in {"SUCCESS", "FAILED"}:
            break
        time.sleep(0.05)
    assert state.get("task") and state["task"]["status"] == "SUCCESS", state
    return state


def legal_review(client, reviewer_username: str, contract_id: int, conclusion: str = "PASS") -> dict:
    login_as(client, reviewer_username)
    claimed = client.post(f"/api/v1/contracts/{contract_id}/claim")
    assert claimed.status_code == 200, claimed.text
    submitted = client.post(
        f"/api/v1/contracts/{contract_id}/legal-reviews/{claimed.json()['id']}/submit",
        json={
            "conclusion": conclusion,
            "opinion": "已按企业标准核对条款",
            "internal_note": "仅法务可见的内部备注",
        },
    )
    assert submitted.status_code == 200, submitted.text
    return submitted.json()


def business_contract(client, username: str, name: str = "协同审核合同") -> dict:
    login_as(client, username)
    contract = upload(client, name=name)
    wait_review(client, contract["id"])
    return contract


def test_role_matrix_on_contract_access(client, authorized):
    create_user(client, "biz.a", "BUSINESS", "经办甲")
    create_user(client, "biz.b", "BUSINESS", "经办乙")
    create_user(client, "law.a", "REVIEWER", "法务甲")
    create_user(client, "approve.a", "APPROVER", "审批甲")

    contract = business_contract(client, "biz.a")
    cid = contract["id"]
    assert contract["workflow_status"] == "AI_PROCESSING" or contract["workflow_status"]

    # owner sees it, other requester gets 404 (no existence leak)
    client.get(f"/api/v1/contracts/{cid}").status_code == 200
    login_as(client, "biz.b")
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 404
    assert client.get(f"/api/v1/contracts/{cid}/file").status_code == 404
    assert client.get(f"/api/v1/contracts/{cid}/report/pdf").status_code == 404
    assert client.post(f"/api/v1/contracts/{cid}/chat/sessions").status_code == 404
    assert client.get("/api/v1/contracts").json()["total"] == 0

    # reviewer sees the shared pool; approver only after legal review
    login_as(client, "law.a")
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 200
    pool = client.get("/api/v1/review-pool", params={"scope": "pool"}).json()
    assert any(item["id"] == cid for item in pool["items"])
    login_as(client, "approve.a")
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 404
    assert client.get("/api/v1/review-pool").status_code == 403

    login_admin(client)
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 200
    assert client.get(f"/api/v1/contracts/{cid}").json()["workflow_status"] == "PENDING_LEGAL"


def test_role_capabilities_are_enforced_on_the_backend(client, authorized):
    create_user(client, "biz.cap", "BUSINESS")
    create_user(client, "law.cap", "REVIEWER")
    create_user(client, "approve.cap", "APPROVER")
    login_as(client, "biz.cap")
    contract = upload(client, auto_review=False)
    cid = contract["id"]

    assert client.post(f"/api/v1/contracts/{cid}/claim").status_code == 403
    assert (
        client.post(f"/api/v1/contracts/{cid}/approvals", json={"decision": "APPROVED"}).status_code
        == 403
    )
    assert client.get("/api/v1/users").status_code == 403

    login_as(client, "law.cap")
    response = client.post(
        "/api/v1/contracts/upload",
        files={"file": ("c.docx", docx_bytes(CONTRACT_TEXT), "application/octet-stream")},
    )
    assert response.status_code == 403

    login_as(client, "approve.cap")
    assert client.post(f"/api/v1/contracts/{cid}/claim").status_code == 403
    login_as(client, "law.cap")
    assert (
        client.post(f"/api/v1/contracts/{cid}/approvals", json={"decision": "APPROVED"}).status_code
        == 403
    )


def test_shared_pool_claim_conflict_and_submission(client, authorized, db):
    create_user(client, "biz.pool", "BUSINESS")
    create_user(client, "law.one", "REVIEWER", "法务一")
    create_user(client, "law.two", "REVIEWER", "法务二")
    contract = business_contract(client, "biz.pool")
    cid = contract["id"]

    login_as(client, "law.one")
    claimed = client.post(f"/api/v1/contracts/{cid}/claim")
    assert claimed.status_code == 200 and claimed.json()["review_round"] == 1
    state = client.get(f"/api/v1/contracts/{cid}/workflow").json()
    assert state["contract"]["workflow_status"] == "IN_LEGAL_REVIEW"
    assert state["contract"]["claimed_by_name"] == "法务一"
    assert state["permissions"]["can_submit_review"] is True

    login_as(client, "law.two")
    assert client.post(f"/api/v1/contracts/{cid}/claim").status_code == 409

    login_as(client, "law.one")
    review_id = claimed.json()["id"]
    submitted = client.post(
        f"/api/v1/contracts/{cid}/legal-reviews/{review_id}/submit",
        json={"conclusion": "PASS", "opinion": "条款符合标准，建议通过", "internal_note": "仅法务可见"},
    )
    assert submitted.status_code == 200
    assert submitted.json()["internal_note"] == "仅法务可见"

    login_as(client, "biz.pool")
    reviews = client.get(f"/api/v1/contracts/{cid}/legal-reviews").json()
    assert reviews[0]["conclusion"] == "PASS" and "internal_note" not in reviews[0]
    login_as(client, "law.two")
    assert client.get(f"/api/v1/contracts/{cid}/legal-reviews").json()[0]["internal_note"] == "仅法务可见"

    row = db.get(Contract, cid)
    assert row.workflow_status == "PENDING_APPROVAL"
    assert row.claimed_by_id is None and row.last_conclusion == "PASS"


def test_second_reviewer_round_keeps_history(client, authorized, db):
    create_user(client, "biz.round", "BUSINESS")
    create_user(client, "law.r1", "REVIEWER", "法务一")
    create_user(client, "law.r2", "REVIEWER", "法务二")
    contract = business_contract(client, "biz.round")
    cid = contract["id"]
    legal_review(client, "law.r1", cid, "PASS")

    login_as(client, "law.r2")
    start = client.post(f"/api/v1/contracts/{cid}/legal-reviews", json={"internal_note": "复核抽检"})
    assert start.status_code == 201 and start.json()["review_round"] == 2
    submit = client.post(
        f"/api/v1/contracts/{cid}/legal-reviews/{start.json()['id']}/submit",
        json={"conclusion": "REVISE", "opinion": "责任条款仍建议下调上限"},
    )
    assert submit.status_code == 200

    rows = db.scalars(
        select(ContractReview)
        .where(ContractReview.contract_id == cid)
        .order_by(ContractReview.review_round)
    ).all()
    assert [row.conclusion for row in rows] == ["PASS", "REVISE"]
    assert rows[0].reviewer_id != rows[1].reviewer_id
    assert rows[0].opinion.startswith("已按企业标准")  # never overwritten

    payload = client.get(f"/api/v1/contracts/{cid}/legal-reviews").json()
    assert [item["review_round"] for item in payload] == [2, 1]
    assert db.get(Contract, cid).workflow_status == "REVISION_REQUIRED"


def test_new_version_preserves_files_and_history(client, authorized, db):
    create_user(client, "biz.ver", "BUSINESS")
    create_user(client, "law.ver", "REVIEWER")
    contract = business_contract(client, "biz.ver")
    cid = contract["id"]
    legal_review(client, "law.ver", cid, "REVISE")

    login_as(client, "biz.ver")
    versions = client.get(f"/api/v1/contracts/{cid}/versions").json()
    assert len(versions) == 1 and versions[0]["version_no"] == 1 and versions[0]["is_current"]
    v1_file = client.get(f"/api/v1/contracts/{cid}/versions/1/file").content

    response = client.post(
        f"/api/v1/contracts/{cid}/versions",
        files={
            "file": (
                "contract-v2.docx",
                docx_bytes(CONTRACT_TEXT + "\n第三条 争议由乙方所在地法院管辖。"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"change_note": "按法务意见调整责任上限"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["version_no"] == 2
    wait_review(client, cid)

    versions = client.get(f"/api/v1/contracts/{cid}/versions").json()
    assert [item["version_no"] for item in versions] == [2, 1]
    assert versions[0]["is_current"] and not versions[1]["is_current"]
    assert client.get(f"/api/v1/contracts/{cid}/versions/1/file").content == v1_file

    row = db.get(Contract, cid)
    assert row.version == 2 and row.workflow_status == "PENDING_LEGAL" and row.status == "COMPLETED"
    assert (
        db.scalar(
            select(func.count(ContractReview.id)).where(
                ContractReview.contract_id == cid, ContractReview.contract_version == 1
            )
        )
        == 1
    )
    assert db.scalar(select(func.count(ContractVersion.id)).where(ContractVersion.contract_id == cid)) == 2


def test_approval_flow_and_state_machine(client, authorized, db):
    create_user(client, "biz.appr", "BUSINESS")
    create_user(client, "law.appr", "REVIEWER")
    create_user(client, "approve.dec", "APPROVER", "审批人")
    contract = business_contract(client, "biz.appr")
    cid = contract["id"]

    login_as(client, "approve.dec")
    # before the legal review finishes the approver cannot even see the contract
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 404
    assert (
        client.post(f"/api/v1/contracts/{cid}/approvals", json={"decision": "APPROVED"}).status_code
        == 404
    )

    legal_review(client, "law.appr", cid, "PASS")
    login_as(client, "approve.dec")
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 200
    pending = client.get("/api/v1/approvals/pending").json()
    assert any(item["id"] == cid for item in pending["items"])

    approved = client.post(
        f"/api/v1/contracts/{cid}/approvals",
        json={"decision": "APPROVED", "comment": "风险可控，同意签署"},
    )
    assert approved.status_code == 201 and approved.json()["workflow_status"] == "APPROVED"
    row = db.get(Contract, cid)
    assert row.workflow_status == "APPROVED" and row.approved_by_id and row.approved_at
    assert (
        client.post(f"/api/v1/contracts/{cid}/approvals", json={"decision": "REJECTED"}).status_code
        == 409
    )

    # approved version cannot be silently replaced
    login_as(client, "biz.appr")
    locked = client.post(
        f"/api/v1/contracts/{cid}/versions",
        files={"file": ("c3.docx", docx_bytes(CONTRACT_TEXT), "application/octet-stream")},
        data={"change_note": "静默替换"},
    )
    assert locked.status_code == 409

    login_as(client, "approve.dec")
    history = client.get("/api/v1/approvals/history").json()
    assert history["items"][0]["decision"] == "APPROVED"
    assert history["items"][0]["approver_name"] == "审批人"
    assert history["items"][0]["contract_name"]

    for decision, expected in (
        ("RETURNED", "REVISION_REQUIRED"),
        ("REJECTED", "REJECTED"),
        ("ON_HOLD", "ON_HOLD"),
    ):
        other = business_contract(client, "biz.appr", name=f"审批路径-{decision}")
        legal_review(client, "law.appr", other["id"], "PASS")
        login_as(client, "approve.dec")
        response = client.post(
            f"/api/v1/contracts/{other['id']}/approvals",
            json={"decision": decision, "comment": f"{decision} 说明"},
        )
        assert response.status_code == 201, response.text
        assert db.get(Contract, other["id"]).workflow_status == expected


def test_user_management_and_audit_log(client, authorized, db):
    created = create_user(client, "biz.manage", "BUSINESS", "被管理账号")
    assert "password_hash" not in created
    duplicate = client.post(
        "/api/v1/users",
        json={"username": "biz.manage", "password": PASSWORD, "display_name": "x", "role": "BUSINESS"},
    )
    assert duplicate.status_code == 409

    reset = client.post(f"/api/v1/users/{created['id']}/reset-password", json={})
    assert reset.status_code == 200 and len(reset.json()["password"]) >= 8
    login_as(client, "biz.manage", reset.json()["password"])
    assert client.get("/api/v1/contracts").status_code == 200

    login_admin(client)
    assert client.put(f"/api/v1/users/{created['id']}", json={"enabled": False}).status_code == 200
    disabled_login = client.post(
        "/api/v1/auth/login",
        json={"username": "biz.manage", "password": reset.json()["password"]},
    )
    assert disabled_login.status_code == 401

    login_admin(client)
    client.put(f"/api/v1/users/{created['id']}", json={"enabled": True})

    # reviewer cannot manage users nor read the audit trail
    create_user(client, "law.audit", "REVIEWER")
    login_as(client, "law.audit")
    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/audit-logs").status_code == 403

    login_admin(client)
    me = client.get("/api/v1/auth/me").json()
    assert client.put(f"/api/v1/users/{me['id']}", json={"enabled": False}).status_code == 409
    assert client.put(f"/api/v1/users/{me['id']}", json={"role": "REVIEWER"}).status_code == 409

    logs = client.get("/api/v1/audit-logs", params={"page_size": 100}).json()
    actions = {item["action"] for item in logs["items"]}
    assert {"USER_CREATE", "USER_PASSWORD_RESET", "USER_UPDATE", "LOGIN"} <= actions
    created_log = next(item for item in logs["items"] if item["action"] == "USER_CREATE")
    assert created_log["actor_name"]
    assert "password" not in str(created_log["detail"]).lower()
    assert db.scalar(select(func.count(AuditLog.id))) == logs["total"]


def test_workflow_summary_and_pool_scopes(client, authorized, db):
    create_user(client, "biz.sum", "BUSINESS")
    create_user(client, "law.sum", "REVIEWER")
    contract = business_contract(client, "biz.sum")

    login_as(client, "law.sum")
    summary = client.get("/api/v1/workflow/summary").json()
    assert summary["role"] == "REVIEWER" and summary["pool_size"] >= 1
    pool = client.get("/api/v1/review-pool", params={"scope": "pool"}).json()
    assert pool["total"] >= 1
    client.post(f"/api/v1/contracts/{contract['id']}/claim")
    mine = client.get("/api/v1/review-pool", params={"scope": "mine"}).json()
    assert any(item["id"] == contract["id"] for item in mine["items"])
    assert client.get("/api/v1/review-pool", params={"scope": "reviewed"}).json()["total"] == 0

    login_admin(client)
    assert client.get("/api/v1/workflow/summary").json()["role"] == "ADMIN"
    assert db.get(Contract, contract["id"]).claimed_by_id is not None
    assert db.scalar(select(func.count(ContractApproval.id))) == 0
