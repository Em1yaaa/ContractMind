import copy
from datetime import datetime, timezone

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import hasher
from app.models import Contract, ContractClause, ContractPage, ReviewTask, User
from app.schemas.relationships import CompanyDossier
from app.services.enterprise_lookup import QccClient, query_company
from app.services.enterprise_risk import summarize_risk
from app.services.relationships import (
    build_relationship_analysis,
    candidates,
    cross_clause_findings,
    read_dossier,
)

NAME = "测试启明科技有限公司"
OTHER = "测试远航科技有限公司"
TEXT = f"甲方：{NAME}\n乙方：{OTHER}\n第一条 签署后一次性支付全部价款。\n第二条 到货十日内验收合格。"


def result():
    return {
        "id": 1,
        "name": "关联测试合同",
        "review_version": 1,
        "pages": [{"page_number": 1, "normalized_text": TEXT}],
        "elements": [],
        "visual_findings": [],
        "clauses": [
            {
                "id": 1,
                "clause_number": "第一条",
                "clause_title": "付款",
                "clause_text": "第一条 签署后一次性支付全部价款。",
                "page_start": 1,
            },
            {
                "id": 2,
                "clause_number": "第二条",
                "clause_title": "验收",
                "clause_text": "第二条 到货十日内验收合格。",
                "page_start": 1,
            },
        ],
    }


def company(rid, name):
    return {
        "id": rid,
        "name": name,
        "source_title": "测试来源",
        "source_url": "https://example.org/record",
        "as_of": "2026-01-01",
    }


def test_candidates_are_grounded_not_generated_or_seal_authentication():
    data = result()
    data["elements"] = [{"key": "party_a", "value": "虚构幻觉有限公司", "source_text": "虚构幻觉有限公司"}]
    data["visual_findings"] = [
        {
            "finding_type": "SEAL",
            "related_party": "印章待核验有限公司",
            "status": "UNCERTAIN",
            "page_number": 1,
            "bbox": [1, 2, 5, 8],
        }
    ]
    items = candidates(data)
    assert {p["name"] for p in items} == {NAME, OTHER, "印章待核验有限公司"}
    assert items[-1]["evidence"][0]["quote"] == ""
    assert "待核验" in items[-1]["origins"][0]
    graph = build_relationship_analysis(data, CompanyDossier())
    assert graph["relationships"] == []
    assert all(p["match_status"] == "UNRESOLVED" for p in graph["parties"])


def test_cross_clause_requires_distinct_clauses_and_literal_quotes():
    data = result()
    findings = cross_clause_findings(data["clauses"])
    assert findings[0]["id"] == "payment_acceptance"
    for evidence, clause in zip(findings[0]["evidence"], data["clauses"]):
        assert evidence["quote"] in clause["clause_text"]
    single = [{**data["clauses"][0], "clause_text": "签署后支付全部价款，十日内验收合格。"}]
    assert cross_clause_findings(single) == []
    safe = [{**c, "clause_text": "双方协商确定合理条款。"} for c in data["clauses"]]
    assert cross_clause_findings(safe) == []


@pytest.mark.parametrize(
    "texts,code",
    [
        (["乙方承担无限责任。", "乙方赔偿责任上限为合同金额。"], "liability_scope"),
        (["提交北京仲裁委员会仲裁。", "向合同履行地人民法院提起诉讼。"], "dispute_path"),
        (["不得向第三方披露信息。", "乙方可以公开研究成果。"], "confidential_disclosure"),
    ],
)
def test_cross_clause_other_patterns(texts, code):
    clauses = [
        {"id": i + 1, "clause_number": str(i), "clause_text": t, "page_start": 1} for i, t in enumerate(texts)
    ]
    assert cross_clause_findings(clauses)[0]["id"] == code


def test_ambiguous_names_no_automatic_group_merge_and_no_input_mutation():
    dossier = CompanyDossier(companies=[company("one", NAME), company("two", NAME)])
    data = result()
    original = copy.deepcopy(data)
    response = build_relationship_analysis(data, dossier)
    assert response["parties"][0]["match_status"] == "AMBIGUOUS"
    assert not response["companies"] and response["warnings"]
    assert original == data


def test_two_hops_cycles_and_no_inferred_parent():
    records = [company(str(i), NAME if i == 0 else f"第{i}关联有限公司") for i in range(5)]
    rels = [
        {
            "source_id": str(i),
            "target_id": str(i + 1),
            "kind": "HOLDS",
            "holding_percent": 100,
            "source_title": "测试关系",
            "source_url": "https://example.org/relations",
            "as_of": "2026-01-01",
        }
        for i in range(4)
    ]
    response = build_relationship_analysis(result(), CompanyDossier(companies=records, relationships=rels))
    assert {c["id"] for c in response["companies"]} == {"0", "1", "2"}
    assert all(r["kind"] == "HOLDS" for r in response["relationships"])


@pytest.mark.parametrize(
    "patch",
    [
        {"source_url": "javascript:alert(1)"},
        {"as_of": "2999-01-01"},
        {"credit_code": "bad"},
    ],
)
def test_bad_sources_rejected(patch):
    with pytest.raises(ValidationError):
        CompanyDossier(companies=[{**company("a", NAME), **patch}])


def test_dangling_relationship_rejected():
    with pytest.raises(ValidationError):
        CompanyDossier(
            companies=[company("a", NAME)],
            relationships=[
                {
                    "source_id": "a",
                    "target_id": "absent",
                    "kind": "PARENT_OF",
                    "source_title": "来源",
                    "source_url": "https://example.org",
                    "as_of": "2026-01-01",
                }
            ],
        )


@pytest.fixture
def reviewed(authorized, db):
    contract = Contract(
        owner_id=1,
        name="图谱测试",
        original_filename="test.docx",
        stored_filename="graph-test.docx",
        file_type="docx",
        file_size=100,
        sha256="g" * 64,
        review_version=1,
        status="COMPLETED",
        risk_score=72,
    )
    db.add(contract)
    db.flush()
    db.add(
        ContractPage(
            contract_id=contract.id,
            review_version=1,
            page_number=1,
            normalized_text=TEXT,
            extraction_method="docx",
        )
    )
    db.add(
        ReviewTask(
            contract_id=contract.id,
            review_version=1,
            status="SUCCESS",
            provider="mock",
            model="mock",
            result_snapshot={"review_version": 1},
        )
    )
    for c in result()["clauses"]:
        db.add(
            ContractClause(
                contract_id=contract.id,
                review_version=1,
                clause_number=c["clause_number"],
                clause_title=c["clause_title"],
                clause_text=c["clause_text"],
                page_start=1,
                page_end=1,
                position_start=0,
                position_end=30,
            )
        )
    db.commit()
    return contract


def test_api_auth_version_import_audit_score_and_no_get_network(authorized, db, reviewed, monkeypatch):
    def blocked(*_args, **_kwargs):
        raise AssertionError("GET cannot query QCC")

    monkeypatch.setattr("app.api.relationships.query_company", blocked)
    url = f"/api/v1/contracts/{reviewed.id}/relationships"
    assert authorized.get(url).json()["findings"]
    assert authorized.get(url + "?version=99").status_code == 404
    assert authorized.get(f"/api/v1/contracts/{reviewed.id}").json()["risk_score"] == 72
    payload = {"companies": [company("test", NAME)], "relationships": []}
    response = authorized.put(url + "/dossier?version=1", json=payload)
    assert response.status_code == 200
    assert response.json()["audit"]["imported_by"] == 1
    assert read_dossier(reviewed.id, 1)[0].companies[0].name == NAME
    assert read_dossier(reviewed.id, 2)[0].companies == []
    payload["companies"][0]["source_kind"] = "qcc"
    assert authorized.put(url + "/dossier?version=1", json=payload).status_code == 422
    assert authorized.put(url + "/dossier?version=1", content=b" " * (512 * 1024 + 1)).status_code == 413
    user = User(
        username="othergraph", display_name="他人", role="BUSINESS", password_hash=hasher.hash("Test1234!")
    )
    db.add(user)
    db.commit()
    login = authorized.post("/api/v1/auth/login", json={"username": "othergraph", "password": "Test1234!"})
    authorized.headers["Authorization"] = "Bearer " + login.json()["access_token"]
    assert authorized.get(url).status_code == 404
    assert authorized.put(url + "/dossier?version=1", json=payload).status_code == 403
    assert (
        authorized.post(
            url + "/lookup?version=1", json={"party_id": "x", "company_name": NAME, "consent": True}
        ).status_code
        == 404
    )


def test_lookup_cache_consent_and_scopes(authorized, reviewed, monkeypatch):
    calls = []

    def fake(name, code, **kwargs):
        calls.append(kwargs)
        return CompanyDossier(companies=[company("qcc-test", name)]), {
            "company_id": "qcc-test",
            "company_name": name,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "tools": [],
            "partial": False,
            "risk_scan": {"private_raw": True},
            "risk_details": {},
            "include_relations_done": kwargs["include_relations"],
            "risk_verified": kwargs["verify_risk"],
        }

    monkeypatch.setattr("app.api.relationships.query_company", fake)
    url = f"/api/v1/contracts/{reviewed.id}/relationships"
    party = authorized.get(url).json()["parties"][0]
    body = {"party_id": party["id"], "company_name": party["name"], "consent": True}
    assert authorized.post(url + "/lookup?version=1", json={**body, "consent": False}).status_code == 422
    response = authorized.post(url + "/lookup?version=1", json=body)
    assert response.status_code == 200 and len(calls) == 1
    assert "private_raw" not in response.text
    assert authorized.post(url + "/lookup?version=1", json=body).json()["cache_hit"]
    assert len(calls) == 1
    assert (
        authorized.post(url + "/lookup?version=1", json={**body, "include_relations": True}).status_code
        == 200
    )
    assert len(calls) == 2 and calls[-1]["cached"]


def mock_qcc(monkeypatch, *, failure=None, mismatch=False):
    calls = []

    class FakeClient:
        def __init__(self, server="company", **_kwargs):
            self.server = server

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def call(self, tool, key):
            calls.append((tool, key))
            if tool == failure:
                raise AppError("QCC_LIMITED", "额度不足", 429)
            name = OTHER if mismatch else NAME
            if tool == "get_company_registration_info":
                return {"企业名称": name, "登记状态": "存续"}
            if tool == "get_company_risk_scan":
                return {"企业名称": name, "风险因子扫描": [{"风险因子": "裁判文书", "条目数": 15}]}
            fields = {
                "get_shareholder_info": ("股东信息", "股东名称"),
                "get_external_investments": ("对外投资信息", "被投资企业名称"),
                "get_actual_controller": ("实际控制人信息", "实际控制人名称"),
                "get_branches": ("分支机构信息", "企业名称"),
            }
            field, label = fields[tool]
            return {"企业名称": name, field: [{label: OTHER, "持股比例": "100.0000%"}]}

    monkeypatch.setattr("app.services.enterprise_lookup.QccClient", FakeClient)
    return calls


def test_minimal_lookup_two_calls_expansion_only_four_and_no_false_high(monkeypatch):
    calls = mock_qcc(monkeypatch)
    first, audit = query_company(NAME)
    assert len(calls) == 2 and len(first.companies) == 1
    assert audit["risk_assessment"]["level"] == "REVIEW"
    expanded, audit = query_company(NAME, include_relations=True, cached=(first, audit))
    assert len(calls) == 6
    assert {r.kind for r in expanded.relationships} == {"HOLDS", "CONTROLS", "BRANCH_OF"}
    assert all(r.proportion_text == "100.0000%" for r in expanded.relationships)
    assert "PARENT_OF" not in {r.kind for r in expanded.relationships}


def test_partial_provider_failure_keeps_registration_and_identity_mismatch_stops(monkeypatch):
    calls = mock_qcc(monkeypatch, failure="get_company_risk_scan")
    dossier, audit = query_company(NAME)
    assert len(dossier.companies) == 1 and audit["partial"]
    assert audit["risk_assessment"]["level"] == "UNKNOWN"
    calls = mock_qcc(monkeypatch, mismatch=True)
    with pytest.raises(AppError) as error:
        query_company(NAME)
    assert error.value.code == "QCC_IDENTITY_MISMATCH" and len(calls) == 1


def test_risk_red_requires_current_details_not_counts_or_removed_records():
    scan = {"企业名称": NAME, "风险因子扫描": [{"风险因子": "失信信息", "条目数": 2}]}
    assert summarize_risk(NAME, {}, scan, {}, [])["level"] == "REVIEW"
    current = {"企业名称": NAME, "失信信息": [{"执行法院": "测试法院", "案号": "测试案号"}]}
    risk = summarize_risk(NAME, {}, scan, {"get_dishonest_info": current}, [])
    assert risk["level"] == "HIGH" and risk["evidence"][0]["tool"] == "get_dishonest_info"
    current["失信信息"][0]["移出日期"] = "2026-01-01"
    assert summarize_risk(NAME, {}, scan, {"get_dishonest_info": current}, [])["level"] == "REVIEW"
    assert summarize_risk(NAME, {"registration_status": "注销"}, None, {}, [])["level"] == "HIGH"
    assert summarize_risk(NAME, {"registration_status": "存续"}, None, {}, [])["level"] == "UNKNOWN"


def test_empty_risk_scan_is_not_safe_rating():
    scan = {"企业名称": NAME, "风险因子扫描": [{"风险因子": f"测试维度{i}", "条目数": 0} for i in range(35)]}
    risk = summarize_risk(NAME, {}, scan, {}, [])
    assert risk["level"] == "NO_SIGNALS" and "无风险" not in risk["label"]
    assert "不是信用评级" in risk["scope"]


@pytest.mark.parametrize("text", ["验收前不得支付全部价款。", "签署后无需支付全部价款。"])
def test_negative_payment_obligations_not_reversed(text):
    data = result()
    data["clauses"][0]["clause_text"] = text
    assert cross_clause_findings(data["clauses"]) == []


def test_risk_does_not_transfer_to_another_named_entity():
    detail = {"企业名称": NAME, "失信信息": [{"被执行人名称": OTHER, "执行法院": "测试法院"}]}
    risk = summarize_risk(NAME, {}, None, {"get_dishonest_info": detail}, [])
    assert risk["level"] == "UNKNOWN" and not risk["evidence"]


def test_mcp_transport_only_allowlisted_host_and_no_redirect(monkeypatch):
    import json

    original = httpx.Client
    monkeypatch.setattr(get_settings(), "qcc_api_key", "unit-test-secret")
    requests = []

    def handle(request):
        requests.append(request)
        body = json.loads(request.content)
        assert str(request.url) == "https://agent.qcc.com/mcp/company/stream"
        assert request.headers["Authorization"] == "Bearer unit-test-secret"
        if body["method"] == "notifications/initialized":
            return httpx.Response(202)
        result = (
            {"protocolVersion": "2024-11-05"}
            if body["method"] == "initialize"
            else {"content": [{"type": "text", "text": json.dumps({"企业名称": NAME})}]}
        )
        return httpx.Response(
            200,
            text="data: " + json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": result}) + "\n\n",
            headers={"Content-Type": "text/event-stream"},
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs)
    )
    with QccClient() as client:
        assert client.call("get_company_registration_info", NAME)["企业名称"] == NAME
        with pytest.raises(ValueError):
            client.call("unknown_remote_tool", NAME)
    assert len(requests) == 3
