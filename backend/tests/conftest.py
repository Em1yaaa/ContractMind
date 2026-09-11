import os
import tempfile
from pathlib import Path

import httpx
import pytest

TEST_ROOT = Path(tempfile.mkdtemp(prefix="scr-pytest-"))
os.environ.update(
    {
        "DATABASE_URL": "sqlite:///" + (TEST_ROOT / "test.db").as_posix(),
        "STORAGE_ROOT": str(TEST_ROOT),
        "JWT_SECRET_KEY": "test-secret-" + "x" * 48,
        "DEMO_ADMIN_USERNAME": "testadmin",
        "DEMO_ADMIN_PASSWORD": "TestAdmin@2026!",
        "LLM_PROVIDER": "mock",
        "VISION_PROVIDER": "none",
        "LLM_ALLOW_MOCK_FALLBACK": "false",
        "OCR_PROVIDER": "rapid",
        "APP_ENV": "test",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.scripts.seed import seed  # noqa: E402


@pytest.fixture(autouse=True)
def no_real_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Tests must never use real network/model APIs")

    # Block real HTTP transports, while allowing Windows asyncio's local socketpair.
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)


@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed()
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client(db):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def authorized(client):
    response = client.post(
        "/api/v1/auth/login", json={"username": "testadmin", "password": "TestAdmin@2026!"}
    )
    assert response.status_code == 200
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
    return client
