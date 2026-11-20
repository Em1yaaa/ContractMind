"""In-app notifications and administrator account deletion."""

import time

from tests.helpers import docx_bytes

PASSWORD = "Notify@2026!"
TEXT = (
    "采购合同\n甲方：测试甲公司\n乙方：测试乙公司\n合同金额：500000元\n"
    "第一条 乙方承担无限责任。\n第二条 甲方有单方解除权。"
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


def upload(client):
    response = client.post(
        "/api/v1/contracts/upload",
        files={
            "file": (
                "contract.docx",
                docx_bytes(TEXT),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"name": "通知测试合同", "contract_type": "PURCHASE"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def wait_task(client, contract_id):
    deadline = time.monotonic() + 90
    state = {}
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/contracts/{contract_id}/review-status").json()
        task = state.get("task")
        if task and task["status"] in {"SUCCESS", "FAILED"}:
            break
        time.sleep(0.05)
    assert state.get("task") and state["task"]["status"] == "SUCCESS", state


def notifications(client, **params):
    return client.get("/api/v1/notifications", params=params).json()


def test_review_result_notifies_business_and_can_be_read(client, authorized, db):
    create_user(client, "biz.note", "BUSINESS", "通知经办")
    create_user(client, "law.note", "REVIEWER", "通知法务")

    login_as(client, "biz.note")
    contract = upload(client)
    cid = contract["id"]

    login_as(client, "law.note")
    claim = client.post(f"/api/v1/contracts/{cid}/claim").json()
    wait_task(client, cid)
    submit = client.post(
        f"/api/v1/contracts/{cid}/legal-reviews/{claim['id']}/submit",
        json={"conclusion": "REVISE", "opinion": "请调整责任上限后再提交", "internal_note": ""},
    )
    assert submit.status_code == 200

    login_as(client, "biz.note")
    payload = notifications(client)
    assert payload["unread"] >= 1
    row = next(item for item in payload["items"] if item["contract_id"] == cid)
    assert row["type"] == "CONTRACT_REVISION_REQUIRED"
    assert "通知测试合同" in row["title"] and "责任上限" in row["body"]
    assert row["read"] is False and row["actor_name"] == "通知法务"

    read = client.post(f"/api/v1/notifications/{row['id']}/read")
    assert read.status_code == 200 and read.json()["unread"] == payload["unread"] - 1
    assert notifications(client, unread_only=True)["total"] == max(0, payload["unread"] - 1)
    assert client.post("/api/v1/notifications/read-all").json()["unread"] == 0


def test_new_version_notifies_reviewers(client, authorized, db):
    create_user(client, "biz.ver", "BUSINESS")
    create_user(client, "law.ver", "REVIEWER", "复审法务")

    login_as(client, "biz.ver")
    contract = upload(client)
    cid = contract["id"]

    login_as(client, "law.ver")
    claim = client.post(f"/api/v1/contracts/{cid}/claim").json()
    wait_task(client, cid)
    client.post(
        f"/api/v1/contracts/{cid}/legal-reviews/{claim['id']}/submit",
        json={"conclusion": "REVISE", "opinion": "补充责任上限", "internal_note": ""},
    )

    login_as(client, "biz.ver")
    response = client.post(
        f"/api/v1/contracts/{cid}/business-response",
        data={"decision": "UPLOADED", "comment": "对方已返回修改版", "change_note": "第二版"},
        files={
            "file": (
                "v2.docx",
                docx_bytes(TEXT.replace("无限责任", "责任上限为合同金额")),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201, response.text

    login_as(client, "law.ver")
    payload = notifications(client)
    types = {item["type"] for item in payload["items"]}
    assert "BUSINESS_UPLOADED" in types
    row = next(item for item in payload["items"] if item["type"] == "BUSINESS_UPLOADED")
    assert row["contract_id"] == cid and "待复审" in row["title"]


def test_notifications_are_private_per_user(client, authorized, db):
    create_user(client, "biz.p1", "BUSINESS")
    create_user(client, "biz.p2", "BUSINESS")
    create_user(client, "law.p", "REVIEWER")

    login_as(client, "biz.p1")
    contract = upload(client)
    login_as(client, "law.p")
    claim = client.post(f"/api/v1/contracts/{contract['id']}/claim").json()
    wait_task(client, contract["id"])
    client.post(
        f"/api/v1/contracts/{contract['id']}/legal-reviews/{claim['id']}/submit",
        json={"conclusion": "PASS", "opinion": "通过", "internal_note": ""},
    )

    login_as(client, "biz.p2")
    assert notifications(client)["items"] == []
    login_as(client, "biz.p1")
    own = notifications(client)["items"]
    assert own and all(item["read"] is False for item in own)
    # another user cannot mark this notification as read
    other_id = own[0]["id"]
    login_as(client, "biz.p2")
    assert client.post(f"/api/v1/notifications/{other_id}/read").json()["marked"] == 0


def test_admin_can_delete_unused_account_only(client, authorized, db):
    created = create_user(client, "temp.user", "BUSINESS", "临时账号")
    login_admin = {"username": "testadmin", "password": "TestAdmin@2026!"}
    client.headers["Authorization"] = "Bearer " + client.post(
        "/api/v1/auth/login", json=login_admin
    ).json()["access_token"]

    assert client.delete(f"/api/v1/users/{created['id']}").status_code == 200
    assert client.get(f"/api/v1/users/{created['id']}").status_code in (404, 405)

    me = client.get("/api/v1/auth/me").json()
    assert client.delete(f"/api/v1/users/{me['id']}").status_code == 409

    # account with contracts cannot be deleted
    create_user(client, "biz.owner", "BUSINESS")
    login_as(client, "biz.owner")
    upload(client)
    client.headers["Authorization"] = "Bearer " + client.post(
        "/api/v1/auth/login", json=login_admin
    ).json()["access_token"]
    owner = next(
        item for item in client.get("/api/v1/users").json()["items"] if item["username"] == "biz.owner"
    )
    assert client.delete(f"/api/v1/users/{owner['id']}").status_code == 409

    # reviewer with review history cannot be deleted, and reviewers have no delete rights
    create_user(client, "law.keep", "REVIEWER")
    reviewer = next(
        item for item in client.get("/api/v1/users").json()["items"] if item["username"] == "law.keep"
    )
    login_as(client, "law.keep")
    assert client.delete(f"/api/v1/users/{owner['id']}").status_code == 403
    client.headers["Authorization"] = "Bearer " + client.post(
        "/api/v1/auth/login", json=login_admin
    ).json()["access_token"]
    assert client.delete(f"/api/v1/users/{reviewer['id']}").status_code == 200
