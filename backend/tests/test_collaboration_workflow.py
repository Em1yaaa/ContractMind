"""Collaboration workflow: three roles, shared pool, legal revisions and the
business coordination loop.  All model calls are Mock (conftest blocks HTTP).
"""

import time

from sqlalchemy import func, select

from app.models import (
    AuditLog,
    Contract,
    ContractBusinessResponse,
    ContractReview,
    ContractVersion,
)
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


def fresh(db, contract_id: int) -> Contract:
    db.expire_all()
    return db.get(Contract, contract_id)


def business_contract(client, username: str, name: str = "协同审核合同") -> dict:
    login_as(client, username)
    return upload(client, name=name)


def claim(client, username: str, contract_id: int, wait: bool = True) -> dict:
    login_as(client, username)
    response = client.post(f"/api/v1/contracts/{contract_id}/claim")
    assert response.status_code == 200, response.text
    if wait:
        wait_review(client, contract_id)
    return response.json()


def submit(client, username: str, contract_id: int, review_id: int, conclusion: str, opinion: str = "意见") -> dict:
    login_as(client, username)
    response = client.post(
        f"/api/v1/contracts/{contract_id}/legal-reviews/{review_id}/submit",
        json={"conclusion": conclusion, "opinion": opinion, "internal_note": "仅法务可见"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def respond(client, contract_id: int, decision: str, comment: str = "", file_bytes: bytes | None = None):
    data = {"decision": decision, "comment": comment, "change_note": "协商结果"}
    files = None
    if file_bytes is not None:
        files = {
            "file": (
                "counterparty-v.docx",
                file_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        }
    return client.post(f"/api/v1/contracts/{contract_id}/business-response", data=data, files=files)


def test_three_roles_and_pass_ends_the_flow(client, authorized, db):
    create_user(client, "biz.a", "BUSINESS", "经办甲")
    create_user(client, "biz.b", "BUSINESS", "经办乙")
    create_user(client, "law.a", "REVIEWER", "法务甲")

    contract = business_contract(client, "biz.a")
    cid = contract["id"]

    # requester scope
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 200
    login_as(client, "biz.b")
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 404
    assert client.get(f"/api/v1/contracts/{cid}/file").status_code == 404
    assert client.get("/api/v1/contracts").json()["total"] == 0

    # reviewer sees the shared pool, business cannot claim or review
    login_as(client, "law.a")
    assert client.get(f"/api/v1/contracts/{cid}").status_code == 200
    pool = client.get("/api/v1/review-pool", params={"scope": "pool"}).json()
    assert any(item["id"] == cid for item in pool["items"])
    login_as(client, "biz.a")
    assert client.post(f"/api/v1/contracts/{cid}/claim").status_code == 403

    review = claim(client, "law.a", cid)
    submitted = submit(client, "law.a", cid, review["id"], "PASS", "条款符合企业标准")
    assert submitted["conclusion"] == "PASS"
    row = fresh(db, cid)
    assert row.workflow_status == "PASSED"
    assert row.claimed_by_id is None
    # flow is finished: no approval step exists
    assert client.get("/api/v1/approvals/pending").status_code in (403, 404)


def test_review_requires_revision_role_and_pool_conflict(client, authorized, db):
    create_user(client, "biz.cap", "BUSINESS")
    create_user(client, "law.one", "REVIEWER", "法务一")
    create_user(client, "law.two", "REVIEWER", "法务二")
    contract = business_contract(client, "biz.cap")
    cid = contract["id"]

    login_as(client, "law.one")
    response = client.post(
        "/api/v1/contracts/upload",
        files={"file": ("c.docx", docx_bytes(CONTRACT_TEXT), "application/octet-stream")},
    )
    assert response.status_code == 403

    login_as(client, "biz.cap")
    assert client.get("/api/v1/users").status_code == 403
    assert client.post(f"/api/v1/contracts/{cid}/legal-reviews", json={}).status_code == 403

    claim(client, "law.one", cid)
    login_as(client, "law.two")
    assert client.post(f"/api/v1/contracts/{cid}/claim").status_code == 409


def test_reviewer_upload_revision_and_business_agrees(client, authorized, db):
    create_user(client, "biz.rev", "BUSINESS")
    create_user(client, "law.rev", "REVIEWER", "法务修订")
    contract = business_contract(client, "biz.rev")
    cid = contract["id"]
    review = claim(client, "law.rev", cid)

    # legal revision draft: new version, origin REVIEWER, flow still in review
    response = client.post(
        f"/api/v1/contracts/{cid}/legal-revision",
        files={
            "file": (
                "legal-revision.docx",
                docx_bytes(CONTRACT_TEXT.replace("无限责任", "责任以合同金额为限")),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"note": "修订责任上限"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["origin"] == "REVIEWER" and response.json()["version_no"] == 2
    row = fresh(db, cid)
    assert row.workflow_status == "IN_LEGAL_REVIEW" and row.version == 2

    submit(client, "law.rev", cid, review["id"], "REVISE", "请与对方协商责任上限")
    row = fresh(db, cid)
    assert row.workflow_status == "WAITING_BUSINESS" and row.last_conclusion == "REVISE"

    # requester sees the opinion but not the internal note
    login_as(client, "biz.rev")
    reviews = client.get(f"/api/v1/contracts/{cid}/legal-reviews").json()
    assert reviews[0]["opinion"].startswith("请与对方协商") and "internal_note" not in reviews[0]
    versions = client.get(f"/api/v1/contracts/{cid}/versions").json()
    assert [v["origin"] for v in versions] == ["REVIEWER", "BUSINESS"]

    # agree with the legal draft -> waiting for re-review
    agreed = respond(client, cid, "AGREED", "与对方协商一致，采用法务修订稿")
    assert agreed.status_code == 201 and agreed.json()["workflow_status"] == "PENDING_REREVIEW"
    assert fresh(db, cid).version == 2

    # reviewer re-reviews and closes the flow
    rereview = claim(client, "law.rev", cid)
    submit(client, "law.rev", cid, rereview["id"], "PASS", "复审通过")
    assert fresh(db, cid).workflow_status == "PASSED"

    # passed contracts are locked
    login_as(client, "biz.rev")
    locked = client.post(
        f"/api/v1/contracts/{cid}/versions",
        files={"file": ("v3.docx", docx_bytes(CONTRACT_TEXT), "application/octet-stream")},
        data={"change_note": "静默替换"},
    )
    assert locked.status_code == 409
    assert client.delete(f"/api/v1/contracts/{cid}").status_code == 409


def test_business_uploads_counterparty_version(client, authorized, db):
    create_user(client, "biz.up", "BUSINESS")
    lawyer = create_user(client, "law.up", "REVIEWER")
    create_user(client, "law.other", "REVIEWER")
    contract = business_contract(client, "biz.up")
    cid = contract["id"]
    review = claim(client, "law.up", cid)
    submit(client, "law.up", cid, review["id"], "REVISE", "需要修改付款条款")

    login_as(client, "biz.up")
    response = respond(
        client,
        cid,
        "UPLOADED",
        "对方已返回修改版",
        docx_bytes(CONTRACT_TEXT.replace("500000元", "300000元")),
    )
    assert response.status_code == 201, response.text
    assert response.json()["workflow_status"] == "PENDING_REREVIEW"

    row = fresh(db, cid)
    assert row.version == 2 and row.workflow_status == "PENDING_REREVIEW"
    # The reviewer who handled the previous round keeps ownership; no re-claim is required.
    assert row.claimed_by_id == lawyer["id"]
    login_as(client, "law.other")
    assert client.post(f"/api/v1/contracts/{cid}/claim").status_code == 409
    login_as(client, "law.up")
    mine = client.get("/api/v1/review-pool", params={"scope": "mine"}).json()
    assert any(item["id"] == cid for item in mine["items"])
    versions = client.get(f"/api/v1/contracts/{cid}/versions").json()
    assert versions[0]["origin"] == "BUSINESS" and versions[0]["is_current"]
    assert versions[1]["is_current"] is False

    rereview = claim(client, "law.up", cid)
    submit(client, "law.up", cid, rereview["id"], "PASS", "复审通过")
    assert fresh(db, cid).workflow_status == "PASSED"
    assert (
        db.scalar(
            select(func.count(ContractBusinessResponse.id)).where(
                ContractBusinessResponse.contract_id == cid
            )
        )
        == 1
    )


def test_business_asks_for_more_changes_and_reviewer_continues(client, authorized, db):
    create_user(client, "biz.more", "BUSINESS")
    create_user(client, "law.more", "REVIEWER", "法务继续")
    contract = business_contract(client, "biz.more")
    cid = contract["id"]
    review = claim(client, "law.more", cid)
    submit(client, "law.more", cid, review["id"], "REVISE", "建议修改责任条款")

    login_as(client, "biz.more")
    response = respond(client, cid, "NEED_MORE", "对方只接受部分修改，请法务再看一版")
    assert response.status_code == 201
    row = fresh(db, cid)
    assert row.workflow_status == "IN_LEGAL_REVIEW"
    assert row.claimed_by_id is not None

    state = client.get(f"/api/v1/contracts/{cid}/workflow").json()
    assert state["open_review"] and state["open_review"]["review_round"] == 2
    assert state["responses"][0]["decision"] == "NEED_MORE"

    login_as(client, "law.more")
    submit(client, "law.more", cid, state["open_review"]["id"], "REJECT", "对方新增不利条款，不建议签署")
    assert fresh(db, cid).workflow_status == "REJECTED"
    assert (
        db.scalar(
            select(func.count(ContractReview.id)).where(ContractReview.contract_id == cid)
        )
        == 2
    )
    assert fresh(db, cid).version == 1


def test_business_cannot_respond_twice_and_state_is_enforced(client, authorized, db):
    create_user(client, "biz.state", "BUSINESS")
    create_user(client, "law.state", "REVIEWER")
    contract = business_contract(client, "biz.state")
    cid = contract["id"]

    login_as(client, "biz.state")
    assert respond(client, cid, "AGREED").status_code == 409  # still待法务审核

    review = claim(client, "law.state", cid)
    submit(client, "law.state", cid, review["id"], "REVISE", "修改")
    login_as(client, "biz.state")
    assert respond(client, cid, "AGREED", "同意").status_code == 201
    assert respond(client, cid, "AGREED", "重复提交").status_code == 409
    # requester cannot submit a legal review conclusion
    assert (
        client.post(
            f"/api/v1/contracts/{cid}/legal-reviews/{review['id']}/submit",
            json={"conclusion": "PASS", "opinion": "越过法务"},
        ).status_code
        == 403
    )


def test_user_management_and_audit_log(client, authorized, db):
    created = create_user(client, "biz.manage", "BUSINESS", "被管理账号")
    assert "password_hash" not in created
    duplicate = client.post(
        "/api/v1/users",
        json={"username": "biz.manage", "password": PASSWORD, "display_name": "x", "role": "BUSINESS"},
    )
    assert duplicate.status_code == 409
    # the approval role no longer exists
    assert (
        client.post(
            "/api/v1/users",
            json={"username": "approver.x", "password": PASSWORD, "display_name": "x", "role": "APPROVER"},
        ).status_code
        == 422
    )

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

    roles = {item["code"] for item in client.get("/api/v1/users").json()["roles"]}
    assert roles == {"ADMIN", "BUSINESS", "REVIEWER"}

    create_user(client, "law.audit", "REVIEWER")
    login_as(client, "law.audit")
    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/audit-logs").status_code == 403

    login_admin(client)
    logs = client.get("/api/v1/audit-logs", params={"page_size": 100}).json()
    actions = {item["action"] for item in logs["items"]}
    assert {"USER_CREATE", "USER_PASSWORD_RESET", "USER_UPDATE", "LOGIN"} <= actions
    assert db.scalar(select(func.count(AuditLog.id))) == logs["total"]


def test_pool_scopes_and_summary(client, authorized, db):
    create_user(client, "biz.sum", "BUSINESS")
    create_user(client, "law.sum", "REVIEWER")
    contract = business_contract(client, "biz.sum")
    cid = contract["id"]

    login_as(client, "law.sum")
    summary = client.get("/api/v1/workflow/summary").json()
    assert summary["role"] == "REVIEWER" and summary["pool_size"] >= 1
    assert client.get("/api/v1/review-pool", params={"scope": "pool"}).json()["total"] >= 1
    assert client.get("/api/v1/review-pool", params={"scope": "rereview"}).json()["total"] == 0

    review = claim(client, "law.sum", cid)
    submit(client, "law.sum", cid, review["id"], "REVISE", "需要修改")
    assert client.get("/api/v1/review-pool", params={"scope": "reviewed"}).json()["total"] == 1

    login_as(client, "biz.sum")
    assert respond(client, cid, "AGREED").status_code == 201
    login_as(client, "law.sum")
    # Ownership stays with the original reviewer, so it is a "mine" task, not an unclaimed pool item.
    assert client.get("/api/v1/review-pool", params={"scope": "rereview"}).json()["total"] == 0
    assert client.get("/api/v1/review-pool", params={"scope": "mine"}).json()["total"] == 1
    assert client.get("/api/v1/workflow/summary").json()["my_reviewing"] == 1

    login_admin(client)
    assert client.get("/api/v1/workflow/summary").json()["role"] == "ADMIN"
    assert (
        db.scalar(select(func.count(ContractVersion.id)).where(ContractVersion.contract_id == cid))
        == 1
    )
