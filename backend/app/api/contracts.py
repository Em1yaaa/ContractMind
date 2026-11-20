import shutil
from pathlib import Path

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from sqlalchemy import func, select

from app.api.dependencies import DB, BusinessUser, CurrentUser, ModelSettings
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.workflow import (
    ROLE_ADMIN,
    ROLE_BUSINESS,
    ROLE_REVIEWER,
    VERSION_ORIGIN_BUSINESS,
    WF_PENDING_LEGAL,
)
from app.llm.factory import LLMFactory
from app.models import Contract, ContractPage, ContractVersion, ReviewTask, RiskFinding, VisualFinding
from app.report.service import ReportService
from app.repositories.contracts import (
    RESULT_MODELS,
    contract_result,
    get_contract,
    serialize,
    version_rows,
    visible_contracts_filter,
)
from app.services.audit import record_audit
from app.services.tasks import create_review_task
from app.services.upload import save_ordered_image_uploads, save_upload
from app.services.workflow import enriched_contract

router = APIRouter(tags=["合同与审核"])


def apply_business_metadata(
    db,
    contract: Contract,
    *,
    name: str,
    partner_name: str,
    amount: str,
    contract_type: str,
    business_context: str,
    our_party_role: str = "ANY",
) -> None:
    if name.strip():
        contract.name = name.strip()[:255]
    contract.partner_name = partner_name.strip()[:255]
    contract.amount = amount.strip()[:80]
    if contract_type.strip():
        contract.contract_type = contract_type.strip().upper()[:40]
    contract.business_context = business_context.strip()[:4000]
    contract.our_party_role = (our_party_role or "ANY").strip().upper()[:20] or "ANY"
    db.add(
        ContractVersion(
            contract_id=contract.id,
            version_no=1,
            stored_filename=contract.stored_filename,
            original_filename=contract.original_filename,
            file_type=contract.file_type,
            file_size=contract.file_size,
            sha256=contract.sha256,
            uploaded_by_id=contract.owner_id,
            change_note="首次上传",
            origin=VERSION_ORIGIN_BUSINESS,
            is_current=True,
        )
    )
    db.commit()


def start_pipeline(request: Request, db, contract: Contract, config: ModelSettings) -> ReviewTask:
    task, created = create_review_task(db, contract, LLMFactory.create(config))
    if created:
        request.app.state.task_runner.submit(contract.id, task.id)
    return task


@router.post("/contracts/upload", status_code=201)
async def upload(
    request: Request,
    db: DB,
    user: BusinessUser,
    file: UploadFile | None = File(None),
    files: list[UploadFile] | None = File(None),
    name: str = Form(""),
    partner_name: str = Form(""),
    amount: str = Form(""),
    contract_type: str = Form(""),
    business_context: str = Form(""),
    our_party_role: str = Form("ANY"),
):
    batch = files or []
    uploads = ([file] if file else []) + batch
    try:
        if not uploads:
            raise AppError("INVALID_FILE", "请选择合同文件")
        if file and batch:
            raise AppError("INVALID_FILE", "单份文档与多张图片不能同时上传")
        contract = (
            await save_ordered_image_uploads(batch, db, user)
            if batch
            else await save_upload(file, db, user)
        )
        apply_business_metadata(
            db,
            contract,
            name=name,
            partner_name=partner_name,
            amount=amount,
            contract_type=contract_type,
            business_context=business_context,
            our_party_role=our_party_role,
        )
        # Submitting a contract only files it: the AI pre-review is started by
        # the legal reviewer when the contract is claimed from the shared pool.
        contract.workflow_status = WF_PENDING_LEGAL
        db.commit()
        record_audit(
            db,
            user,
            "CONTRACT_UPLOAD",
            target_type="contract",
            target_id=contract.id,
            detail={"name": contract.name},
            request=request,
        )
        db.commit()
        return enriched_contract(db, contract)
    finally:
        for upload_file in uploads:
            await upload_file.close()


@router.get("/contracts")
def list_contracts(
    db: DB,
    user: CurrentUser,
    q: str = Query("", max_length=100),
    status: str | None = None,
    workflow_status: str | None = None,
    contract_type: str | None = None,
    mine: bool = False,
    assigned: bool = False,
    unclaimed: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = []
    visibility = visible_contracts_filter(user)
    if visibility is not None:
        filters.append(visibility)
    if mine:
        filters.append(Contract.owner_id == user.id)
    if assigned:
        filters.append(Contract.claimed_by_id == user.id)
    if unclaimed:
        filters.append(Contract.claimed_by_id.is_(None))
    if q:
        filters.append(Contract.name.contains(q, autoescape=True))
    if status:
        filters.append(Contract.status == status)
    if workflow_status:
        filters.append(Contract.workflow_status == workflow_status)
    if contract_type:
        filters.append(Contract.contract_type == contract_type)
    total = db.scalar(select(func.count(Contract.id)).where(*filters))
    risk_counts = (
        select(RiskFinding.contract_id, RiskFinding.review_version, func.count().label("count"))
        .group_by(RiskFinding.contract_id, RiskFinding.review_version)
        .subquery()
    )
    rows = db.execute(
        select(Contract, func.coalesce(risk_counts.c.count, 0))
        .outerjoin(
            risk_counts,
            (risk_counts.c.contract_id == Contract.id)
            & (risk_counts.c.review_version == Contract.review_version),
        )
        .where(*filters)
        .order_by(Contract.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for contract, count in rows:
        item = enriched_contract(db, contract)
        item["risk_count"] = count
        items.append(item)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/contracts/{contract_id}")
def detail(contract_id: int, db: DB, user: CurrentUser, version: int | None = Query(None, ge=1)):
    contract = get_contract(db, contract_id, user)
    result = contract_result(db, contract, version)
    result["collaboration"] = enriched_contract(db, contract)
    return result


@router.delete("/contracts/{contract_id}")
def remove_contract(contract_id: int, request: Request, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    if user.role not in (ROLE_ADMIN, ROLE_BUSINESS):
        raise AppError("FORBIDDEN", "当前角色不能删除合同", 403)
    if user.role == ROLE_BUSINESS and contract.owner_id != user.id:
        raise AppError("CONTRACT_NOT_FOUND", "合同不存在或无权访问", 404)
    if contract.workflow_status == "PASSED":
        raise AppError("CONTRACT_PASSED", "审核已通过的合同不能删除，请联系管理员", 409)
    if db.scalar(
        select(ReviewTask.id).where(
            ReviewTask.contract_id == contract_id, ReviewTask.status.in_(["PENDING", "RUNNING"])
        )
    ):
        raise AppError("REVIEW_RUNNING", "审核中不能删除合同", 409)
    stored_files = [
        row.stored_filename
        for row in db.scalars(
            select(ContractVersion).where(ContractVersion.contract_id == contract_id)
        )
    ]
    stored = contract.stored_filename
    record_audit(
        db,
        user,
        "CONTRACT_DELETE",
        target_type="contract",
        target_id=contract_id,
        detail={"name": contract.name, "workflow_status": contract.workflow_status},
        request=request,
    )
    db.delete(contract)
    db.commit()
    root = get_settings().storage_root.resolve()
    for name in {stored, *stored_files}:
        original = (root / "contracts" / name).resolve()
        if original.is_relative_to(root / "contracts"):
            original.unlink(missing_ok=True)
    for kind in ("pages", "crops", "reports", "relationships", "attachments"):
        target = (root / kind / str(contract_id)).resolve()
        if target.is_relative_to(root / kind) and target.exists():
            shutil.rmtree(target)
    return {"ok": True}


@router.post("/contracts/{contract_id}/review", status_code=202)
@router.post("/contracts/{contract_id}/re-review", status_code=202)
def start_review(
    contract_id: int,
    request: Request,
    db: DB,
    user: CurrentUser,
    config: ModelSettings,
):
    # AI analysis is a legal-review action; requesters only submit documents.
    if user.role not in (ROLE_ADMIN, ROLE_REVIEWER):
        raise AppError("FORBIDDEN", "只有法务审核员可以发起 AI 预审", 403)
    contract = get_contract(db, contract_id, user)
    if (
        db.scalar(
            select(func.count()).select_from(ReviewTask).where(ReviewTask.status.in_(["PENDING", "RUNNING"]))
        )
        or 0
    ) >= 20:
        raise AppError("QUEUE_FULL", "本地审核队列已满，请稍后重试", 429)
    task = start_pipeline(request, db, contract, config)
    return serialize(task)


@router.get("/contracts/{contract_id}/review-status")
def review_status(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    task = db.scalar(
        select(ReviewTask)
        .where(ReviewTask.contract_id == contract_id, ReviewTask.review_version == contract.review_version)
        .order_by(ReviewTask.id.desc())
    )
    return {
        "contract_status": contract.status,
        "workflow_status": contract.workflow_status,
        "warnings": contract.warnings,
        "task": serialize(task) if task else None,
    }


@router.get("/contracts/{contract_id}/reviews")
def review_history(contract_id: int, db: DB, user: CurrentUser):
    get_contract(db, contract_id, user)
    return [
        serialize(task)
        for task in db.scalars(
            select(ReviewTask)
            .where(ReviewTask.contract_id == contract_id)
            .order_by(ReviewTask.review_version.desc())
        )
    ]


def register_result_route(path: str, key: str) -> None:
    def endpoint(contract_id: int, db: DB, user: CurrentUser, version: int | None = Query(None, ge=1)):
        contract = get_contract(db, contract_id, user)
        return [serialize(row) for row in version_rows(db, RESULT_MODELS[key], contract, version)]

    endpoint.__name__ = "get_" + key
    router.add_api_route("/contracts/{contract_id}/" + path, endpoint, methods=["GET"])


for path, key in [
    ("pages", "pages"),
    ("clauses", "clauses"),
    ("elements", "elements"),
    ("risks", "risks"),
    ("visual-findings", "visual_findings"),
    ("clause-comparisons", "clause_comparisons"),
    ("missing-clauses", "missing_clauses"),
]:
    register_result_route(path, key)


def safe_resource(path: Path, media_type: str) -> FileResponse:
    root = get_settings().storage_root.resolve()
    if not path.resolve().is_relative_to(root) or not path.is_file():
        raise AppError("FILE_NOT_FOUND", "资源不存在", 404)
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/contracts/{contract_id}/file")
def original_file(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    return FileResponse(
        get_settings().storage_root / "contracts" / contract.stored_filename,
        filename=contract.original_filename,
        media_type="application/octet-stream",
        headers={"Cache-Control": "private, no-store"},
    )


@router.get("/contracts/{contract_id}/pages/{page_id}/image")
def page_image(contract_id: int, page_id: int, db: DB, user: CurrentUser):
    get_contract(db, contract_id, user)
    page = db.get(ContractPage, page_id)
    if not page or page.contract_id != contract_id or not page.image_path:
        raise AppError("FILE_NOT_FOUND", "此页没有渲染图片", 404)
    return safe_resource(get_settings().storage_root / page.image_path, "image/png")


@router.get("/contracts/{contract_id}/visual-findings/{finding_id}/image")
def crop_image(contract_id: int, finding_id: int, db: DB, user: CurrentUser):
    get_contract(db, contract_id, user)
    finding = db.get(VisualFinding, finding_id)
    if not finding or finding.contract_id != contract_id or not finding.evidence_image:
        raise AppError("FILE_NOT_FOUND", "候选区域图片不存在", 404)
    return safe_resource(get_settings().storage_root / finding.evidence_image, "image/png")


@router.get("/contracts/{contract_id}/report/html")
def html_report(contract_id: int, db: DB, user: CurrentUser, version: int | None = Query(None, ge=1)):
    result = contract_result(db, get_contract(db, contract_id, user), version)
    if not result["task"]:
        raise AppError("REVIEW_REQUIRED", "请先启动审核", 409)
    return HTMLResponse(
        ReportService().html(result),
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:",
            "Cache-Control": "no-store",
        },
    )


@router.get("/contracts/{contract_id}/report/pdf")
def pdf_report(contract_id: int, db: DB, user: CurrentUser, version: int | None = Query(None, ge=1)):
    result = contract_result(db, get_contract(db, contract_id, user), version)
    if not result["task"]:
        raise AppError("REVIEW_REQUIRED", "请先启动审核", 409)
    try:
        return Response(
            ReportService().pdf(result),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="review-{contract_id}-v{result["review_version"]}.pdf"',
                "Cache-Control": "no-store",
            },
        )
    except Exception as exc:
        raise AppError("REPORT_FAILED", "PDF 生成失败，请导出 HTML 报告", 500) from exc
