from datetime import datetime, timezone
from threading import Lock

from fastapi import APIRouter, Query, Request

from app.api.dependencies import DB, AdminUser, CurrentUser
from app.core.errors import AppError
from app.repositories.contracts import contract_result, get_contract
from app.schemas.relationships import CompanyDossier, EnterpriseLookup
from app.services.enterprise_lookup import TOOLS, query_company
from app.services.relationships import (
    build_relationship_analysis,
    candidates,
    normalize_name,
    read_dossier,
    save_dossier,
)

router = APIRouter(tags=["企业关系与关联分析"])
lookup_lock = Lock()


@router.get("/contracts/{contract_id}/relationships")
def analysis(contract_id: int, db: DB, user: CurrentUser, version: int | None = Query(None, ge=1)):
    result = contract_result(db, get_contract(db, contract_id, user), version)
    dossier, audit = read_dossier(contract_id, result["review_version"])
    return build_relationship_analysis(result, dossier, audit)


@router.put("/contracts/{contract_id}/relationships/dossier")
async def import_dossier(
    contract_id: int, request: Request, db: DB, user: AdminUser, version: int = Query(..., ge=1)
):
    result = contract_result(db, get_contract(db, contract_id, user), version)
    if not result.get("task") or result["task"]["status"] in ("PENDING", "RUNNING"):
        raise AppError("REVIEW_NOT_READY", "请等待当前版本审核结束后导入企业资料", 409)
    # Bound the body before JSON parsing, including chunked requests.
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 512 * 1024:
            raise AppError("IMPORT_TOO_LARGE", "企业关系文件不能超过 512 KB", 413)
    try:
        payload = CompanyDossier.model_validate_json(raw)
    except ValueError:
        raise AppError(
            "INVALID_DOSSIER", "资料格式不正确：请检查企业 ID、关系端点、来源链接与资料日期", 422
        ) from None
    if any(item.source_kind != "imported" for item in [*payload.companies, *payload.relationships]):
        raise AppError("INVALID_DOSSIER", "手动导入不能标记为企查查在线查询结果", 422)
    if not lookup_lock.acquire(blocking=False):
        raise AppError("LOOKUP_BUSY", "企业资料正在更新，请稍后再导入", 409)
    try:
        audit = save_dossier(contract_id, version, payload, user.id)
    finally:
        lookup_lock.release()
    return build_relationship_analysis(result, payload, audit)


@router.post("/contracts/{contract_id}/relationships/lookup")
def lookup(
    contract_id: int, payload: EnterpriseLookup, db: DB, user: CurrentUser, version: int = Query(..., ge=1)
):
    result = contract_result(db, get_contract(db, contract_id, user), version)
    if not result.get("task") or result["task"]["status"] in ("PENDING", "RUNNING"):
        raise AppError("REVIEW_NOT_READY", "请等待当前版本审核结束后查询企业资料", 409)
    if not lookup_lock.acquire(blocking=False):
        raise AppError("LOOKUP_BUSY", "已有企业查询正在进行，请稍后重试", 409)
    try:
        old, audit = read_dossier(contract_id, version)
        eligible = {p["id"] for p in candidates(result)}
        eligible.update(
            n["id"]
            for n in build_relationship_analysis(result, old, audit)["entity_graph"]["nodes"]
            if n["kind"] == "company"
            and any(c.id == n["id"][8:] and c.entity_type == "ORGANIZATION" for c in old.companies)
        )
        if payload.party_id not in eligible:
            raise AppError("UNKNOWN_PARTY", "主体候选已变化，或所选主体不是企业，请重新加载当前审核版本", 409)
        previous = audit.get("lookups", [])
        cached = next(
            (
                q
                for q in previous
                if q.get("party_id") == payload.party_id
                and normalize_name(q["company_name"]) == normalize_name(payload.company_name)
                and q.get("credit_code", "") == payload.credit_code
            ),
            None,
        )
        reusable = None
        if cached:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(cached["fetched_at"])).total_seconds()
            if age < (300 if cached.get("partial") else 86400):
                if (not payload.include_relations or cached.get("include_relations_done")) and (
                    not payload.verify_risk or cached.get("risk_verified")
                ):
                    response = build_relationship_analysis(result, old, audit)
                    response["cache_hit"] = True
                    return response
                reusable = (old, cached)
        fresh, lookup_audit = query_company(
            payload.company_name,
            payload.credit_code,
            include_relations=payload.include_relations,
            verify_risk=payload.verify_risk,
            cached=reusable,
        )
        lookup_audit.update(party_id=payload.party_id, credit_code=payload.credit_code, queried_by=user.id)
        records = {c.id: c for c in old.companies}
        for record in fresh.companies:
            existing = records.get(record.id)
            if (
                not existing
                or record.source_tool == "get_company_registration_info"
                or existing.source_tool != "get_company_registration_info"
            ):
                records[record.id] = record
        # Replace previously fetched edges for this queried root, not unrelated subjects.
        root = lookup_audit["company_id"]
        refreshed_tools = {
            tool
            for tool, label in TOOLS.items()
            if any(state["name"] == label and state["status"] == "SUCCESS" for state in lookup_audit["tools"])
        }
        root_source = next(c.source_url for c in fresh.companies if c.id == root)
        relations = {
            (r.source_id, r.target_id, r.kind): r
            for r in old.relationships
            if not (
                payload.include_relations
                and r.source_kind == "qcc"
                and r.source_url == root_source
                and r.source_tool in refreshed_tools
                and root in (r.source_id, r.target_id)
            )
        }
        relations.update({(r.source_id, r.target_id, r.kind): r for r in fresh.relationships})
        try:
            merged = CompanyDossier(companies=list(records.values()), relationships=list(relations.values()))
        except ValueError:
            raise AppError(
                "RELATION_CAPACITY", "当前版本企业资料已达到容量上限，现有资料保留，请管理员整理后重试", 409
            ) from None
        previous = [q for q in previous if q.get("party_id") != payload.party_id]
        saved = save_dossier(contract_id, version, merged, user.id, [*previous, lookup_audit])
        return build_relationship_analysis(result, merged, saved)
    finally:
        lookup_lock.release()
