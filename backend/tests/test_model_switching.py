import json

import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.llm.factory import LLMFactory
from app.llm.providers.local import LocalLLMProvider
from app.llm.providers.mock import MockLLMProvider
from app.llm.service import LLMService
from app.models import LLMCallLog, ReviewTask
from app.schemas.domain import Classification
from app.services.pipeline import ReviewPipeline
from tests.helpers import upload_docx


def mock_http(monkeypatch, handler):
    client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(handler), **kw)
    )


@pytest.mark.parametrize("thinking", [False, True])
def test_local_reasoning_parameters_and_final_json(monkeypatch, thinking):
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={
            "choices": [{"message": {"reasoning": "Private reasoning", "content": '{"ok":true}'},
                         "finish_reason": "stop"}],
        })

    mock_http(monkeypatch, handler)
    provider = LocalLLMProvider(Settings(
        _env_file=None, local_llm_model="self-hosted", local_llm_supports_thinking=True,
        local_llm_context_length=262144, local_llm_supports_vision=True,
    ))
    result = provider.chat([], json_mode=True, max_tokens=2200, max_completion_tokens=3200,
                           enable_thinking=thinking, thinking_budget=1000)
    assert result.content == '{"ok":true}'
    assert captured["max_tokens"] == (3200 if thinking else 2200)
    assert captured["chat_template_kwargs"] == {"enable_thinking": thinking}
    assert "enable_thinking" not in captured and "thinking_budget" not in captured
    assert "max_completion_tokens" not in captured
    assert provider.capabilities.context_length == 262144
    assert provider.capabilities.supports_vision
    assert get_settings().llm_provider == "mock"


@pytest.mark.parametrize("field", ["reasoning", "reasoning_content"])
def test_reasoning_only_is_never_accepted_as_final_answer(monkeypatch, field):
    mock_http(monkeypatch, lambda request: httpx.Response(200, json={
        "choices": [{"message": {field: '{"contract_type":"PURCHASE"}', "content": None},
                     "finish_reason": "stop"}],
        "usage": {"completion_tokens": 700},
    }))
    provider = LocalLLMProvider(Settings(_env_file=None, local_llm_model="test"))
    with pytest.raises(AppError) as failure:
        provider.chat([])
    assert failure.value.code == "LLM_EMPTY"
    assert failure.value.detail["usage"]["completion_tokens"] == 700
    assert "contract_type" not in failure.value.message


def test_model_profiles_require_auth_and_never_return_credentials(client, monkeypatch):
    assert client.get("/api/v1/llm/models").status_code == 401
    config = get_settings()
    monkeypatch.setattr(config, "qwen_api_key", "cloud-private-key")
    monkeypatch.setattr(config, "local_llm_api_key", "local-private-key")
    # Use a fresh authenticated response without printing or storing credentials in fixtures.
    token = client.post("/api/v1/auth/login", json={
        "username": "testadmin", "password": "TestAdmin@2026!",
    }).json()["access_token"]
    result = client.get("/api/v1/llm/models", headers={"Authorization": "Bearer " + token})
    assert result.status_code == 200
    assert {p["id"] for p in result.json()["profiles"]} == {"local", "qwen", "mock"}
    assert "private-key" not in result.text and "api_key" not in result.text


def test_local_is_server_default_and_cloud_remains_an_explicit_option(authorized, monkeypatch):
    config = get_settings()
    monkeypatch.setattr(config, "llm_provider", "local")
    monkeypatch.setattr(config, "local_llm_model", "local-default")
    monkeypatch.setattr(config, "qwen_model", "cloud-optional")
    monkeypatch.setattr(config, "qwen_api_key", "test-key")
    catalog = authorized.get("/api/v1/llm/models").json()
    assert catalog["default_provider"] == "local"
    assert len(catalog["server_session_id"]) == 32
    assert {p["id"] for p in catalog["profiles"]} == {"local", "qwen"}
    # The catalog always describes the server default, even when the tab picked cloud.
    cloud = authorized.get("/api/v1/llm/models", headers={"X-LLM-Provider": "qwen"}).json()
    assert cloud["default_provider"] == "local"
    assert cloud["server_session_id"] == catalog["server_session_id"]


def test_model_session_changes_on_server_restart(db):
    from fastapi.testclient import TestClient

    from app.main import app

    sessions = []
    for _ in range(2):
        with TestClient(app) as browser:
            token = browser.post("/api/v1/auth/login", json={
                "username": "testadmin", "password": "TestAdmin@2026!",
            }).json()["access_token"]
            sessions.append(browser.get("/api/v1/llm/models", headers={
                "Authorization": "Bearer " + token,
            }).json()["server_session_id"])
    assert len(set(sessions)) == 2


def test_review_without_override_uses_local_default_through_the_pipeline(authorized, db, monkeypatch):
    config = get_settings()
    monkeypatch.setattr(config, "llm_provider", "local")
    monkeypatch.setattr(config, "local_llm_model", "local-default")

    def factory(settings=None):
        settings = settings or get_settings()
        provider = MockLLMProvider(settings)
        provider.name, provider.model = settings.llm_provider, settings.local_llm_model
        provider.configured = lambda: True
        return provider

    monkeypatch.setattr(LLMFactory, "create", factory)
    submitted = []
    monkeypatch.setattr(authorized.app.state.task_runner, "submit", lambda *args: submitted.append(args))
    contract = upload_docx(authorized)
    task = authorized.post(f"/api/v1/contracts/{contract['id']}/review").json()
    assert (task["provider"], task["model"]) == ("local", "local-default")
    ReviewPipeline().run(*submitted[0])
    db.expire_all()
    assert db.get(ReviewTask, task["id"]).status == "SUCCESS"
    calls = list(db.scalars(select(LLMCallLog).where(LLMCallLog.task_id == task["id"])))
    assert calls and {(c.provider, c.model) for c in calls} == {("local", "local-default")}


def test_invalid_or_unconfigured_profile_does_not_start_review(authorized, monkeypatch):
    contract = upload_docx(authorized)
    monkeypatch.setattr(get_settings(), "local_llm_model", "")
    for header, status in (("local", 400), ("https://untrusted.invalid", 422)):
        response = authorized.post(f"/api/v1/contracts/{contract['id']}/review",
                                   headers={"X-LLM-Provider": header})
        assert response.status_code == status
    assert authorized.get(f"/api/v1/contracts/{contract['id']}").json()["review_version"] == 0


def test_review_freezes_profile_and_chat_uses_new_selection(authorized, db, monkeypatch):
    config = get_settings()
    monkeypatch.setattr(config, "local_llm_model", "local-at-submit")
    monkeypatch.setattr(config, "qwen_model", "cloud-for-chat")
    monkeypatch.setattr(config, "qwen_api_key", "test-key")

    def factory(settings=None):
        settings = settings or get_settings()
        provider = MockLLMProvider(settings)
        provider.name = settings.llm_provider
        provider.model = {
            "local": settings.local_llm_model, "qwen": settings.qwen_model, "mock": "mock"
        }[provider.name]
        provider.configured = lambda: True
        provider.health_check = lambda: {"status": "CONNECTED", **provider.get_model_info()}
        return provider

    monkeypatch.setattr(LLMFactory, "create", factory)
    submitted = []
    monkeypatch.setattr(authorized.app.state.task_runner, "submit", lambda *args: submitted.append(args))
    contract = upload_docx(authorized)
    response = authorized.post(f"/api/v1/contracts/{contract['id']}/review",
                               headers={"X-LLM-Provider": "local"})
    assert response.status_code == 202
    task = response.json()
    assert (task["provider"], task["model"]) == ("local", "local-at-submit")
    # Both a new browser selection and a changed configured model must leave this queued task intact.
    monkeypatch.setattr(config, "local_llm_model", "local-after-submit")
    state = authorized.get("/api/v1/system/status", headers={"X-LLM-Provider": "qwen"})
    assert state.json()["llm"]["model"] == "cloud-for-chat"
    assert config.llm_provider == "mock"
    ReviewPipeline().run(*submitted[0])
    db.expire_all()
    assert db.get(ReviewTask, task["id"]).status == "SUCCESS"
    calls = list(db.scalars(select(LLMCallLog).where(LLMCallLog.task_id == task["id"])))
    assert calls and {(c.provider, c.model) for c in calls} == {("local", "local-at-submit")}
    session = authorized.post(f"/api/v1/contracts/{contract['id']}/chat/sessions").json()
    chat = authorized.post(f"/api/v1/chat/sessions/{session['id']}/messages",
                           json={"content": "合同有哪些风险？"}, headers={"X-LLM-Provider": "qwen"})
    assert chat.status_code == 201
    assert (chat.json()["provider"], chat.json()["model"]) == ("qwen", "cloud-for-chat")
    assert db.get(ReviewTask, task["id"]).provider == "local"


def test_local_classification_logging_excludes_reasoning(db, monkeypatch):
    mock_http(monkeypatch, lambda request: httpx.Response(200, json={
        "choices": [{"message": {"reasoning": "secret analysis", "content": json.dumps({
            "contract_type": "PURCHASE", "confidence": 0.9, "reason": "采购合同", "evidence": "采购合同",
        })}, "finish_reason": "stop"}],
    }))
    provider = LocalLLMProvider(Settings(_env_file=None, local_llm_model="self-hosted"))
    assert LLMService(db, provider=provider).call(
        "contract_classification", {"text": "采购合同"}, Classification
    ).contract_type == "PURCHASE"
    log = db.scalar(select(LLMCallLog))
    assert log.provider == "local" and log.model == "self-hosted"
    assert "secret analysis" not in json.dumps(log.token_usage)


def test_model_header_is_allowed_by_cors(client):
    response = client.options("/api/v1/system/status", headers={
        "Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization,X-LLM-Provider",
    })
    assert response.status_code == 200
    assert "X-LLM-Provider" in response.headers["access-control-allow-headers"]


def test_local_schema_repair_preserves_unknown_usage_and_request_budgets(db, monkeypatch):
    attempts = []

    def handler(request):
        attempts.append(request)
        result = {
            "contract_type": "INVALID" if len(attempts) == 1 else "PURCHASE",
            "confidence": 0.9, "reason": "采购合同", "evidence": "采购合同",
        }
        return httpx.Response(200, json={
            "choices": [{"message": {"content": json.dumps(result)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        })

    mock_http(monkeypatch, handler)
    provider = LocalLLMProvider(Settings(_env_file=None, local_llm_model="test"))
    assert LLMService(db, provider=provider).call(
        "contract_classification", {"text": "采购合同"}, Classification
    ).contract_type == "PURCHASE"
    log = db.scalar(select(LLMCallLog))
    assert len(attempts) == 2
    assert log.token_usage["total_tokens"] == 60
    assert log.token_usage["reasoning_tokens"] is None
    assert log.token_usage["request_max_tokens"] == 1000
    assert log.token_usage["retry_count"] == 1
