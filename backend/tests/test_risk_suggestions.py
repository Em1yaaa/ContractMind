"""Enterprise risk-treatment suggestion library, AI linkage and reviewer decisions."""

import time

from sqlalchemy import func, select, update

from app.models import ContractRiskSuggestion, RiskSuggestion
from tests.helpers import docx_bytes

PASSWORD = "Suggest@2026!"
TEXT = (
    "采购合同\n甲方：测试甲公司\n乙方：测试乙公司\n合同金额：500000元\n"
    "第一条 乙方承担无限责任。\n第二条 甲方有单方解除权。\n第三条 验收标准由甲方主观决定。"
)


def create_user(client, username, role, display=""):
    response = client.post(
        "/api/v1/users",
        json={
            "username": username,
            "password": PASSWORD,
            "display_name": display or username,
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def login_as(client, username, password=PASSWORD):
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]


def login_admin(client):
    login_as(client, "testadmin", "TestAdmin@2026!")


def library_entry(**overrides) -> dict:
    payload = {
        "risk_type": "UNLIMITED_LIABILITY",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "",
        "name": "无限责任限制",
        "description": "任何一方不得承担无限责任。",
        "recommended_action": "REPLACE",
        "template_text": "任一方因本合同承担的累计赔偿责任不超过合同总金额。",
        "alternatives": [{"label": "备选：按年度费用上限", "text": "累计责任不超过已支付年度服务费的 100%。"}],
        "is_mandatory": True,
        "priority": 80,
        "enabled": True,
    }
    payload.update(overrides)
    return payload


def reset_library(db) -> None:
    """Seed data ships with the project; matching tests start from an empty library."""
    db.execute(update(RiskSuggestion).values(enabled=False))
    db.commit()


def create_library(client, **overrides) -> dict:
    response = client.post("/api/v1/risk-suggestions", json=library_entry(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, party_role="ANY", text=TEXT) -> dict:
    response = client.post(
        "/api/v1/contracts/upload",
        files={
            "file": (
                "contract.docx",
                docx_bytes(text),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"name": "建议库测试合同", "contract_type": "PURCHASE", "our_party_role": party_role},
    )
    assert response.status_code == 201, response.text
    return response.json()


def run_review(client, contract_id) -> None:
    response = client.post(f"/api/v1/contracts/{contract_id}/review")
    assert response.status_code == 202, response.text
    deadline = time.monotonic() + 90
    state = {}
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/contracts/{contract_id}/review-status").json()
        task = state.get("task")
        if task and task["status"] in {"SUCCESS", "FAILED"}:
            break
        time.sleep(0.05)
    assert state.get("task") and state["task"]["status"] == "SUCCESS", state


def suggestions_of(client, contract_id, token="admin"):
    if token == "admin":
        login_admin(client)
    return client.get(f"/api/v1/contracts/{contract_id}/risk-suggestions").json()


def test_admin_manages_library_and_roles_are_enforced(client, authorized, db):
    create_user(client, "biz.lib", "BUSINESS")
    create_user(client, "law.lib", "REVIEWER")

    created = create_library(client)
    assert created["name"] == "无限责任限制" and created["is_mandatory"] is True
    listing = client.get("/api/v1/risk-suggestions").json()
    assert any(row["id"] == created["id"] for row in listing)

    updated = client.put(
        f"/api/v1/risk-suggestions/{created['id']}",
        json=library_entry(name="无限责任限制（改）", enabled=False, priority=90),
    )
    assert updated.status_code == 200 and updated.json()["enabled"] is False
    assert client.get("/api/v1/risk-suggestions", params={"enabled": "false"}).json()
    options = client.get("/api/v1/risk-suggestions/options").json()
    assert options["risk_types"] and options["party_roles"] and options["actions"]

    # reviewer may read the library but never write it
    login_as(client, "law.lib")
    assert client.get("/api/v1/risk-suggestions").status_code == 200
    assert client.get("/api/v1/risk-suggestions/options").status_code == 200
    assert client.post("/api/v1/risk-suggestions", json=library_entry()).status_code == 403
    assert (
        client.put(
            f"/api/v1/risk-suggestions/{created['id']}", json=library_entry()
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/risk-suggestions/{created['id']}").status_code == 403

    # business can neither read nor manage the library
    login_as(client, "biz.lib")
    assert client.get("/api/v1/risk-suggestions").status_code == 403
    assert client.get("/api/v1/risk-suggestions/options").status_code == 403

    login_admin(client)
    assert client.delete(f"/api/v1/risk-suggestions/{created['id']}").status_code == 200


def test_suggestions_match_risk_type_and_contract(client, authorized, db):
    reset_library(db)
    unlimited = create_library(client, name="无限责任-通用")
    create_library(
        client,
        risk_type="LONG_PAYMENT_TERM",
        name="付款期限-通用",
        template_text="付款期限不超过验收后 30 日。",
    )

    contract = upload(client)
    run_review(client, contract["id"])
    rows = suggestions_of(client, contract["id"])
    assert rows
    by_type = {row["risk_type"]: row for row in rows}
    assert "UNLIMITED_LIABILITY" in by_type
    unlimited_row = by_type["UNLIMITED_LIABILITY"]
    assert unlimited_row["source"] == "ENTERPRISE"
    assert unlimited["name"] in unlimited_row["enterprise_text"]
    assert unlimited["template_text"] in unlimited_row["ai_text"]
    assert "结合" in unlimited_row["ai_text"]
    assert unlimited_row["standard_text"] is not None

    # a risk without a library entry falls back to an explicitly labelled AI suggestion
    ai_only = [row for row in rows if row["source"] == "AI_ONLY"]
    assert ai_only, rows
    assert "AI 生成建议" in ai_only[0]["source_label"]
    assert ai_only[0]["ai_text"]


def test_contract_type_and_party_role_filters(client, authorized, db):
    reset_library(db)
    buyer = create_library(
        client,
        name="采购方-责任上限",
        applicable_contract_types=["PURCHASE"],
        party_role="BUYER",
        template_text="买方责任以合同金额为限。",
    )
    supplier = create_library(
        client,
        name="供应方-责任上限",
        applicable_contract_types=["PURCHASE"],
        party_role="SUPPLIER",
        template_text="供应方责任以直接损失为限。",
    )
    create_library(
        client,
        risk_type="UNLIMITED_LIABILITY",
        name="销售合同-责任上限",
        applicable_contract_types=["SALES"],
        party_role="ANY",
        template_text="销售合同专用责任文本。",
    )

    buyer_contract = upload(client, party_role="BUYER")
    run_review(client, buyer_contract["id"])
    buyer_rows = [
        row
        for row in suggestions_of(client, buyer_contract["id"])
        if row["risk_type"] == "UNLIMITED_LIABILITY"
    ]
    assert buyer_rows and buyer_rows[0]["source"] == "ENTERPRISE"
    assert buyer["template_text"] in buyer_rows[0]["enterprise_text"]
    assert supplier["template_text"] not in buyer_rows[0]["enterprise_text"]

    supplier_contract = upload(client, party_role="SUPPLIER")
    run_review(client, supplier_contract["id"])
    supplier_rows = [
        row
        for row in suggestions_of(client, supplier_contract["id"])
        if row["risk_type"] == "UNLIMITED_LIABILITY"
    ]
    assert supplier_rows and supplier_rows[0]["source"] == "ENTERPRISE"
    assert supplier["template_text"] in supplier_rows[0]["enterprise_text"]
    assert buyer["template_text"] not in supplier_rows[0]["enterprise_text"]

    # role-specific entries must not match a contract whose role is unknown
    unknown = upload(client, party_role="ANY")
    run_review(client, unknown["id"])
    unknown_rows = [
        row
        for row in suggestions_of(client, unknown["id"])
        if row["risk_type"] == "UNLIMITED_LIABILITY"
    ]
    assert unknown_rows and unknown_rows[0]["source"] == "AI_ONLY"


def test_reviewer_decisions_and_business_visibility(client, authorized, db):
    reset_library(db)
    create_user(client, "biz.dec", "BUSINESS")
    create_user(client, "law.dec", "REVIEWER", "法务决策")
    create_library(client, name="无限责任-采纳")

    login_as(client, "biz.dec")
    contract = upload(client, party_role="BUYER")
    cid = contract["id"]

    # AI pre-review runs when the reviewer claims the contract
    login_as(client, "law.dec")
    claim = client.post(f"/api/v1/contracts/{cid}/claim")
    assert claim.status_code == 200, claim.text
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/contracts/{cid}/review-status").json()
        if state.get("task") and state["task"]["status"] in {"SUCCESS", "FAILED"}:
            break
        time.sleep(0.05)
    assert state["task"]["status"] == "SUCCESS"

    rows = client.get(f"/api/v1/contracts/{cid}/risk-suggestions").json()
    target = next(row for row in rows if row["risk_type"] == "UNLIMITED_LIABILITY")
    assert target["status"] == "PROPOSED" and target["ai_text"]

    # requester sees nothing before publication
    login_as(client, "biz.dec")
    assert client.get(f"/api/v1/contracts/{cid}/risk-suggestions").json() == []

    # adopt / edit / reject
    login_as(client, "law.dec")
    adopted = client.post(
        f"/api/v1/contracts/{cid}/risk-suggestions/{target['id']}/adopt", json={}
    )
    assert adopted.status_code == 200 and adopted.json()["status"] == "ADOPTED"
    assert adopted.json()["final_text"]

    edited = client.post(
        f"/api/v1/contracts/{cid}/risk-suggestions/{target['id']}/edit",
        json={"final_text": "双方累计责任不超过合同总金额的 100%，故意或重大过失除外。", "note": "补充例外"},
    )
    assert edited.status_code == 200 and edited.json()["status"] == "EDITED"

    alternative = client.post(
        f"/api/v1/contracts/{cid}/risk-suggestions/{target['id']}/adopt",
        json={"alternative_index": 0},
    )
    assert alternative.status_code == 200 and alternative.json()["status"] == "ALTERNATIVE"
    assert "年度服务费" in alternative.json()["final_text"]

    other = next(row for row in rows if row["id"] != target["id"])
    rejected = client.post(
        f"/api/v1/contracts/{cid}/risk-suggestions/{other['id']}/reject",
        json={"reason": "该风险在本交易背景下可接受"},
    )
    assert rejected.status_code == 200 and rejected.json()["status"] == "REJECTED"

    published = client.post(f"/api/v1/contracts/{cid}/risk-suggestions/publish")
    assert published.status_code == 200 and published.json()["published"] >= 1

    login_as(client, "biz.dec")
    business_rows = client.get(f"/api/v1/contracts/{cid}/risk-suggestions").json()
    assert len(business_rows) == 1
    assert business_rows[0]["status"] == "PUBLISHED"
    assert "年度服务费" in business_rows[0]["final_text"]
    assert "ai_text" not in business_rows[0] and "enterprise_text" not in business_rows[0]


def test_revise_submission_publishes_confirmed_suggestions(client, authorized, db):
    create_user(client, "biz.pub", "BUSINESS")
    create_user(client, "law.pub", "REVIEWER")
    create_library(client, name="发布测试")

    login_as(client, "biz.pub")
    contract = upload(client)
    cid = contract["id"]

    login_as(client, "law.pub")
    claim = client.post(f"/api/v1/contracts/{cid}/claim").json()
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/contracts/{cid}/review-status").json()
        if state.get("task") and state["task"]["status"] in {"SUCCESS", "FAILED"}:
            break
        time.sleep(0.05)
    rows = client.get(f"/api/v1/contracts/{cid}/risk-suggestions").json()
    target = next(row for row in rows if row["risk_type"] == "UNLIMITED_LIABILITY")
    client.post(f"/api/v1/contracts/{cid}/risk-suggestions/{target['id']}/adopt", json={})

    submit = client.post(
        f"/api/v1/contracts/{cid}/legal-reviews/{claim['id']}/submit",
        json={"conclusion": "REVISE", "opinion": "请按修改意见与对方协商", "internal_note": ""},
    )
    assert submit.status_code == 200

    login_as(client, "biz.pub")
    business_rows = client.get(f"/api/v1/contracts/{cid}/risk-suggestions").json()
    assert business_rows and business_rows[0]["status"] == "PUBLISHED"


def test_library_changes_do_not_rewrite_history(client, authorized, db):
    create_library(client, name="历史快照", template_text="历史版本建议文本。")
    contract = upload(client)
    run_review(client, contract["id"])
    rows = suggestions_of(client, contract["id"])
    before = next(row for row in rows if row["risk_type"] == "UNLIMITED_LIABILITY")["enterprise_text"]

    login_admin(client)
    library = client.get("/api/v1/risk-suggestions").json()[0]
    client.put(
        f"/api/v1/risk-suggestions/{library['id']}",
        json=library_entry(name="历史快照（已更新）", template_text="更新后的建议文本。"),
    )
    after = next(row for row in suggestions_of(client, contract["id"]) if row["risk_type"] == "UNLIMITED_LIABILITY")
    assert "历史版本建议文本。" in before
    assert after["enterprise_text"] == before
    assert (
        db.scalar(select(func.count(ContractRiskSuggestion.id))) >= 1
        and db.scalar(select(func.count(RiskSuggestion.id))) >= 1
    )


def test_no_approver_role_or_approval_endpoint(client, authorized):
    response = client.post(
        "/api/v1/users",
        json={"username": "approver.x", "password": PASSWORD, "display_name": "x", "role": "APPROVER"},
    )
    assert response.status_code == 422
    assert client.get("/api/v1/approvals/pending").status_code == 404
    roles = {item["code"] for item in client.get("/api/v1/users").json()["roles"]}
    assert roles == {"ADMIN", "BUSINESS", "REVIEWER"}
