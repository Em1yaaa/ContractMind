import jwt

from app.core.security import hasher
from app.models import User
from tests.helpers import upload_docx


def test_health_openapi_login_and_revocation(client):
    assert client.get("/api/v1/health").json()["status"] == "UP"
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert len(client.get("/openapi.json").json()["paths"]) >= 40
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.post("/api/v1/auth/login", json={"username": "testadmin", "password": "wrong"}).status_code
        == 401
    )
    response = client.post(
        "/api/v1/auth/login", json={"username": "testadmin", "password": "TestAdmin@2026!"}
    )
    assert "password_hash" not in response.json()["user"]
    token = response.json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_tampered_and_expired_jwt(client):
    from app.core.security import secret_key

    for token in (
        "not-a-jwt",
        jwt.encode({"sub": "1", "jti": "x", "exp": 1}, secret_key(), algorithm="HS256"),
    ):
        client.headers["Authorization"] = "Bearer " + token
        assert client.get("/api/v1/auth/me").status_code == 401


def test_contract_ownership_and_rbac(authorized, db):
    contract = upload_docx(authorized)
    business = User(
        username="bizuser",
        display_name="业务经办",
        password_hash=hasher.hash("Biz@2026!"),
        role="BUSINESS",
    )
    reviewer = User(
        username="reviewer", display_name="审核员", password_hash=hasher.hash("Review@2026!"), role="REVIEWER"
    )
    db.add_all([business, reviewer])
    db.commit()

    # A business requester only ever sees its own submissions.
    token = authorized.post(
        "/api/v1/auth/login", json={"username": "bizuser", "password": "Biz@2026!"}
    ).json()["access_token"]
    authorized.headers["Authorization"] = "Bearer " + token
    assert authorized.get(f"/api/v1/contracts/{contract['id']}").status_code == 404
    assert authorized.get(f"/api/v1/contracts/{contract['id']}/file").status_code == 404
    assert authorized.get("/api/v1/contracts").json()["total"] == 0
    assert authorized.get("/api/v1/feedback/export/json").status_code == 403
    assert authorized.post("/api/v1/llm/test").status_code == 403

    # Reviewers work on the company-wide pool, but keep admin-only operations blocked.
    token = authorized.post(
        "/api/v1/auth/login", json={"username": "reviewer", "password": "Review@2026!"}
    ).json()["access_token"]
    authorized.headers["Authorization"] = "Bearer " + token
    assert authorized.get(f"/api/v1/contracts/{contract['id']}").status_code == 200
    assert authorized.get(f"/api/v1/contracts/{contract['id']}/file").status_code == 200
    assert authorized.get("/api/v1/contracts").json()["total"] == 1
    assert authorized.get("/api/v1/feedback/export/json").status_code == 403
    assert authorized.post("/api/v1/llm/test").status_code == 403
    assert authorized.get("/api/v1/risk-rules").status_code == 200


def test_password_hash_and_seed_idempotency(db):
    from sqlalchemy import func, select

    from app.models import RiskRule, StandardClause
    from app.scripts.seed import seed

    seed()
    seed()
    assert db.scalar(select(func.count()).select_from(RiskRule)) == 19
    assert db.scalar(select(func.count()).select_from(StandardClause)) == 17
    user = db.scalar(select(User).where(User.username == "testadmin"))
    assert user.password_hash != "TestAdmin@2026!"
    assert hasher.verify("TestAdmin@2026!", user.password_hash)
