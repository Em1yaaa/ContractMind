from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.api.dependencies import DB, CurrentUser, ModelSettings, ReviewerUser
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.workflow import (
    BUSINESS_ACTION_STATES,
    BUSINESS_RESPONSES,
    CONCLUSION_LABELS,
    REVIEW_STATUS_SUBMITTED,
    ROLE_ADMIN,
    ROLE_BUSINESS,
    ROLE_REVIEWER,
    WF_IN_LEGAL_REVIEW,
    WF_PASSED,
    WF_PENDING_LEGAL,
    WF_PENDING_REREVIEW,
    WF_WAITING_BUSINESS,
    WORKFLOW_LABELS,
)
from app.llm.factory import LLMFactory
from app.models import (
    Contract,
    ContractAttachment,
    ContractBusinessResponse,
    ContractReview,
    ContractVersion,
    ReviewTask,
    RiskFinding,
)
from app.repositories.contracts import get_contract
from app.schemas.workflow import ReviewStart, ReviewSubmit
from app.services.audit import record_audit
from app.services.notifications import active_user_ids, notify
from app.services.tasks import create_review_task
from app.services.upload import (
    read_upload,
    safe_upload_name,
    store_upload_bytes,
    validate_content,
    validate_upload_metadata,
)
from app.services.workflow import (
    apply_business_version,
    attachment_payload,
    business_response,
    claim_contract,
    enriched_contract,
    ensure_business_can_respond,
    latest_submitted_review,
    list_versions,
    open_review,
    release_contract,
    response_payload,
    review_payload,
    submit_review,
    upload_legal_revision,
    version_payload,
)

router = APIRouter(tags=["协同审核"])


# --------------------------------------------------------------------------
# Shared pool and reviewer task board
# --------------------------------------------------------------------------
def contract_rows(db, filters, page: int, page_size: int):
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
        .order_by(Contract.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for contract, count in rows:
        item = enriched_contract(db, contract)
        item["risk_count"] = count
        items.append(item)
    total = db.scalar(select(func.count(Contract.id)).where(*filters))
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/review-pool")
def review_pool(
    db: DB,
    user: ReviewerUser,
    scope: str = Query("pool", pattern="^(pool|rereview|mine|reviewed|all)$"),
    q: str = Query("", max_length=100),
    contract_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = []
    if scope == "pool":
        filters += [Contract.workflow_status == WF_PENDING_LEGAL, Contract.claimed_by_id.is_(None)]
    elif scope == "rereview":
        filters += [Contract.workflow_status == WF_PENDING_REREVIEW, Contract.claimed_by_id.is_(None)]
    elif scope == "mine":
        filters += [
            Contract.workflow_status.in_((WF_IN_LEGAL_REVIEW, WF_PENDING_REREVIEW)),
            Contract.claimed_by_id == user.id,
        ]
    elif scope == "reviewed":
        reviewed = select(ContractReview.contract_id).where(
            ContractReview.reviewer_id == user.id,
            ContractReview.status == REVIEW_STATUS_SUBMITTED,
        )
        filters.append(Contract.id.in_(reviewed))
    elif user.role != ROLE_ADMIN:
        filters.append(
            Contract.workflow_status.in_(
                (
                    WF_PENDING_LEGAL,
                    WF_PENDING_REREVIEW,
                    WF_IN_LEGAL_REVIEW,
                    WF_WAITING_BUSINESS,
                    WF_PASSED,
                    "REJECTED",
                )
            )
        )
    if q:
        filters.append(Contract.name.contains(q, autoescape=True))
    if contract_type:
        filters.append(Contract.contract_type == contract_type)
    return contract_rows(db, filters, page, page_size)


@router.get("/workflow/summary")
def summary(db: DB, user: CurrentUser):
    def count(*filters) -> int:
        return int(db.scalar(select(func.count(Contract.id)).where(*filters)) or 0)

    return {
        "role": user.role,
        "role_label": {
            "ADMIN": "超级管理员",
            "BUSINESS": "业务经办人",
            "REVIEWER": "法务审核员",
        }.get(user.role, user.role),
        "workflow": {key: count(Contract.workflow_status == key) for key in WORKFLOW_LABELS},
        "my_reviewing": count(
            Contract.claimed_by_id == user.id,
            Contract.workflow_status.in_((WF_IN_LEGAL_REVIEW, WF_PENDING_REREVIEW)),
        ),
        "my_documents": count(Contract.owner_id == user.id),
        "waiting_business": count(Contract.owner_id == user.id, Contract.workflow_status.in_(
            BUSINESS_ACTION_STATES
        )),
        "pool_size": count(
            Contract.workflow_status == WF_PENDING_LEGAL, Contract.claimed_by_id.is_(None)
        ),
        "rereview_size": count(
            Contract.workflow_status == WF_PENDING_REREVIEW, Contract.claimed_by_id.is_(None)
        ),
    }


# --------------------------------------------------------------------------
# Claim / release
# --------------------------------------------------------------------------
def ensure_ai_task(request: Request, db, contract: Contract, config: ModelSettings) -> ReviewTask | None:
    """Start the AI pre-review for the current version when it has not run yet."""
    latest = db.scalar(
        select(ReviewTask)
        .where(
            ReviewTask.contract_id == contract.id,
            ReviewTask.review_version == contract.review_version,
        )
        .order_by(ReviewTask.id.desc())
    )
    # A completed task belongs to the current file version only. After a new
    # business/legal version is stored, contract.status is UPLOADED again and a
    # fresh AI run is required even if review_version still points at the old run.
    if latest and contract.status == "COMPLETED":
        return latest
    task, created = create_review_task(db, contract, LLMFactory.create(config))
    if created:
        request.app.state.task_runner.submit(contract.id, task.id)
    return task


@router.post("/contracts/{contract_id}/claim")
def claim(
    contract_id: int,
    request: Request,
    db: DB,
    user: ReviewerUser,
    config: ModelSettings,
):
    contract = get_contract(db, contract_id, user)
    review = claim_contract(db, contract, user)
    ensure_ai_task(request, db, contract, config)
    record_audit(
        db,
        user,
        "REVIEW_CLAIM",
        target_type="contract",
        target_id=contract.id,
        detail={"round": review.review_round, "version": review.contract_version},
        request=request,
    )
    db.commit()
    return review_payload(db, review, user)


@router.post("/contracts/{contract_id}/release")
def release(contract_id: int, request: Request, db: DB, user: ReviewerUser):
    contract = get_contract(db, contract_id, user)
    release_contract(db, contract, user)
    record_audit(
        db,
        user,
        "REVIEW_RELEASE",
        target_type="contract",
        target_id=contract.id,
        request=request,
    )
    db.commit()
    return {"ok": True, "workflow_status": contract.workflow_status}


# --------------------------------------------------------------------------
# Legal reviews (independent rounds) and revision drafts
# --------------------------------------------------------------------------
@router.get("/contracts/{contract_id}/legal-reviews")
def legal_reviews(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    rows = db.scalars(
        select(ContractReview)
        .where(ContractReview.contract_id == contract.id)
        .order_by(ContractReview.review_round.desc())
    )
    return [review_payload(db, review, user) for review in rows]


@router.post("/contracts/{contract_id}/legal-reviews", status_code=201)
def start_round(
    contract_id: int,
    body: ReviewStart,
    request: Request,
    db: DB,
    user: ReviewerUser,
):
    contract = get_contract(db, contract_id, user)
    review = claim_contract(db, contract, user)
    if body.internal_note:
        review.internal_note = body.internal_note
    record_audit(
        db,
        user,
        "REVIEW_ROUND_START",
        target_type="contract",
        target_id=contract.id,
        detail={"round": review.review_round, "version": review.contract_version},
        request=request,
    )
    db.commit()
    return review_payload(db, review, user)


@router.post("/contracts/{contract_id}/legal-reviews/{review_id}/submit")
def submit(
    contract_id: int,
    review_id: int,
    body: ReviewSubmit,
    request: Request,
    db: DB,
    user: ReviewerUser,
):
    contract = get_contract(db, contract_id, user)
    review = db.get(ContractReview, review_id)
    if not review or review.contract_id != contract.id:
        raise AppError("NOT_FOUND", "审核记录不存在", 404)
    submit_review(
        db,
        contract,
        review,
        user,
        conclusion=body.conclusion,
        opinion=body.opinion,
        internal_note=body.internal_note,
    )
    record_audit(
        db,
        user,
        "REVIEW_SUBMIT",
        target_type="contract",
        target_id=contract.id,
        detail={
            "round": review.review_round,
            "version": review.contract_version,
            "conclusion": body.conclusion,
            "conclusion_label": CONCLUSION_LABELS.get(body.conclusion, ""),
        },
        request=request,
    )
    db.commit()
    return review_payload(db, review, user)


@router.post("/contracts/{contract_id}/legal-revision", status_code=201)
async def upload_revision(
    contract_id: int,
    request: Request,
    db: DB,
    user: ReviewerUser,
    file: UploadFile = File(...),
    note: str = Form(""),
):
    contract = get_contract(db, contract_id, user)
    original, extension = validate_upload_metadata(file)
    data = await read_upload(file, get_settings().max_upload_size_mb * 1024 * 1024)
    validate_content(data, extension)
    stored, sha256, size = store_upload_bytes(data, extension)
    try:
        version = upload_legal_revision(
            db,
            contract,
            user,
            original=original,
            stored=stored,
            extension=extension,
            size=size,
            sha256=sha256,
            note=note,
        )
    except AppError:
        (get_settings().storage_root / "contracts" / stored).unlink(missing_ok=True)
        raise
    record_audit(
        db,
        user,
        "LEGAL_REVISION_UPLOAD",
        target_type="contract",
        target_id=contract.id,
        detail={"version": version.version_no, "note": note[:200]},
        request=request,
    )
    db.commit()
    payload = version_payload(db, version)
    payload["workflow_status"] = contract.workflow_status
    return payload


# --------------------------------------------------------------------------
# Business coordination response
# --------------------------------------------------------------------------
@router.get("/contracts/{contract_id}/business-responses")
def business_responses(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    rows = db.scalars(
        select(ContractBusinessResponse)
        .where(ContractBusinessResponse.contract_id == contract.id)
        .order_by(ContractBusinessResponse.id.desc())
    )
    return [response_payload(db, row) for row in rows]


@router.post("/contracts/{contract_id}/business-response", status_code=201)
async def respond(
    contract_id: int,
    request: Request,
    db: DB,
    user: CurrentUser,
    decision: str = Form(...),
    comment: str = Form(""),
    file: UploadFile | None = File(None),
    change_note: str = Form(""),
):
    if user.role not in (ROLE_BUSINESS, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有业务经办人可以进行协商反馈", 403)
    if decision not in BUSINESS_RESPONSES:
        raise AppError("INVALID_RESPONSE", "协商结果不合法", 422)
    contract = get_contract(db, contract_id, user)
    last_review = ensure_business_can_respond(db, contract, user, decision)
    version = None
    if decision == "UPLOADED":
        if file is None:
            raise AppError("INVALID_RESPONSE", "请上传对方返回的合同版本", 422)
        original, extension = validate_upload_metadata(file)
        data = await read_upload(file, get_settings().max_upload_size_mb * 1024 * 1024)
        validate_content(data, extension)
        stored, sha256, size = store_upload_bytes(data, extension)
        try:
            result = apply_business_version(
                db,
                contract,
                user,
                original=original,
                stored=stored,
                extension=extension,
                size=size,
                sha256=sha256,
                note=change_note or "对方返回的修改版本",
                requires_rereview=True,
            )
        except AppError:
            (get_settings().storage_root / "contracts" / stored).unlink(missing_ok=True)
            raise
        version = result.version
    response = business_response(
        db,
        contract,
        user,
        decision=decision,
        comment=comment,
        version=version,
        last_review=last_review,
    )
    record_audit(
        db,
        user,
        "BUSINESS_RESPONSE",
        target_type="contract",
        target_id=contract.id,
        detail={"decision": decision, "version": contract.version, "comment": comment[:120]},
        request=request,
    )
    db.commit()
    payload = response_payload(db, response)
    payload["workflow_status"] = contract.workflow_status
    payload["version"] = contract.version
    return payload


# --------------------------------------------------------------------------
# Versions
# --------------------------------------------------------------------------
@router.get("/contracts/{contract_id}/versions")
def versions(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    return [version_payload(db, row) for row in list_versions(db, contract.id)]


@router.get("/contracts/{contract_id}/versions/{version_no}/file")
def version_file(contract_id: int, version_no: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    version = db.scalar(
        select(ContractVersion).where(
            ContractVersion.contract_id == contract.id, ContractVersion.version_no == version_no
        )
    )
    if not version:
        raise AppError("FILE_NOT_FOUND", "版本文件不存在", 404)
    root = get_settings().storage_root.resolve()
    path = (root / "contracts" / version.stored_filename).resolve()
    if not path.is_relative_to(root / "contracts") or not path.is_file():
        raise AppError("FILE_NOT_FOUND", "版本文件不存在", 404)
    return FileResponse(
        path,
        filename=version.original_filename,
        media_type="application/octet-stream",
        headers={"Cache-Control": "private, no-store"},
    )


@router.post("/contracts/{contract_id}/versions", status_code=201)
async def upload_version(
    contract_id: int,
    request: Request,
    db: DB,
    user: CurrentUser,
    file: UploadFile = File(...),
    change_note: str = Form(""),
    name: str = Form(""),
    partner_name: str = Form(""),
    amount: str = Form(""),
    business_context: str = Form(""),
    our_party_role: str = Form(""),
):
    if user.role not in (ROLE_ADMIN, ROLE_BUSINESS):
        raise AppError("FORBIDDEN", "只有业务经办人可以上传新版本", 403)
    contract = get_contract(db, contract_id, user)
    original, extension = validate_upload_metadata(file)
    data = await read_upload(file, get_settings().max_upload_size_mb * 1024 * 1024)
    validate_content(data, extension)
    stored, sha256, size = store_upload_bytes(data, extension)
    rereview = contract.workflow_status == WF_WAITING_BUSINESS
    try:
        result = apply_business_version(
            db,
            contract,
            user,
            original=original,
            stored=stored,
            extension=extension,
            size=size,
            sha256=sha256,
            note=change_note,
            name=name or None,
            partner_name=partner_name or None,
            amount=amount or None,
            business_context=business_context or None,
            our_party_role=our_party_role or None,
            requires_rereview=rereview,
        )
    except AppError:
        (get_settings().storage_root / "contracts" / stored).unlink(missing_ok=True)
        raise
    record_audit(
        db,
        user,
        "CONTRACT_VERSION_UPLOAD",
        target_type="contract",
        target_id=contract.id,
        detail={"version": result.version.version_no, "note": change_note[:200]},
        request=request,
    )
    if rereview:
        notify(
            db,
            active_user_ids(db, (ROLE_REVIEWER,)),
            type="CONTRACT_RESUBMITTED",
            title=f"合同提交新版本，待复审：{contract.name}",
            body=(change_note or "")[:500],
            contract_id=contract.id,
            actor=user,
        )
    db.commit()
    payload = version_payload(db, result.version)
    payload["workflow_status"] = contract.workflow_status
    return payload


# --------------------------------------------------------------------------
# Attachments (business background material)
# --------------------------------------------------------------------------
@router.get("/contracts/{contract_id}/attachments")
def attachments(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    rows = db.scalars(
        select(ContractAttachment)
        .where(ContractAttachment.contract_id == contract.id)
        .order_by(ContractAttachment.id.desc())
    )
    return [attachment_payload(db, row) for row in rows]


@router.post("/contracts/{contract_id}/attachments", status_code=201)
async def upload_attachment(
    contract_id: int,
    request: Request,
    db: DB,
    user: CurrentUser,
    file: UploadFile = File(...),
    note: str = Form(""),
):
    if user.role not in (ROLE_ADMIN, ROLE_BUSINESS):
        raise AppError("FORBIDDEN", "只有业务经办人可以补充附件", 403)
    contract = get_contract(db, contract_id, user)
    if user.role == ROLE_BUSINESS and contract.owner_id != user.id:
        raise AppError("CONTRACT_NOT_FOUND", "合同不存在或无权访问", 404)
    original, extension = validate_upload_metadata(file)
    data = await read_upload(file, get_settings().max_upload_size_mb * 1024 * 1024)
    validate_content(data, extension)
    stored, _, size = store_upload_bytes(data, extension, folder=f"attachments/{contract.id}")
    row = ContractAttachment(
        contract_id=contract.id,
        version_no=contract.version,
        uploaded_by_id=user.id,
        original_filename=safe_upload_name(original),
        stored_filename=f"{contract.id}/{stored}",
        file_type=extension,
        file_size=size,
        note=note[:255],
    )
    db.add(row)
    record_audit(
        db,
        user,
        "CONTRACT_ATTACHMENT_ADD",
        target_type="contract",
        target_id=contract.id,
        detail={"filename": row.original_filename},
        request=request,
    )
    db.commit()
    return attachment_payload(db, row)


@router.get("/contracts/{contract_id}/attachments/{attachment_id}/file")
def attachment_file(contract_id: int, attachment_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    row = db.get(ContractAttachment, attachment_id)
    if not row or row.contract_id != contract.id:
        raise AppError("FILE_NOT_FOUND", "附件不存在", 404)
    root = get_settings().storage_root.resolve()
    path = (root / "attachments" / row.stored_filename).resolve()
    if not path.is_relative_to(root / "attachments") or not path.is_file():
        raise AppError("FILE_NOT_FOUND", "附件不存在", 404)
    return FileResponse(
        path,
        filename=row.original_filename,
        media_type="application/octet-stream",
        headers={"Cache-Control": "private, no-store"},
    )


@router.get("/contracts/{contract_id}/workflow")
def workflow_state(contract_id: int, db: DB, user: CurrentUser):
    """Everything the detail page needs for the collaboration panel."""
    contract = get_contract(db, contract_id, user)
    current = open_review(db, contract.id)
    reviews = [
        review_payload(db, review, user)
        for review in db.scalars(
            select(ContractReview)
            .where(ContractReview.contract_id == contract.id)
            .order_by(ContractReview.review_round.desc())
        )
    ]
    responses = [
        response_payload(db, row)
        for row in db.scalars(
            select(ContractBusinessResponse)
            .where(ContractBusinessResponse.contract_id == contract.id)
            .order_by(ContractBusinessResponse.id.desc())
        )
    ]
    latest = latest_submitted_review(db, contract)
    return {
        "contract": enriched_contract(db, contract),
        "open_review": review_payload(db, current, user) if current else None,
        "reviews": reviews,
        "responses": responses,
        "versions": [version_payload(db, row) for row in list_versions(db, contract.id)],
        "permissions": {
            "can_claim": user.role in (ROLE_REVIEWER, ROLE_ADMIN)
            and contract.workflow_status in (WF_PENDING_LEGAL, WF_PENDING_REREVIEW)
            and contract.claimed_by_id in (None, user.id),
            "can_submit_review": user.role in (ROLE_REVIEWER, ROLE_ADMIN)
            and contract.claimed_by_id == user.id,
            "can_upload_revision": user.role in (ROLE_REVIEWER, ROLE_ADMIN)
            and contract.workflow_status == WF_IN_LEGAL_REVIEW
            and contract.claimed_by_id in (None, user.id),
            "can_business_respond": user.role in (ROLE_BUSINESS, ROLE_ADMIN)
            and (contract.owner_id == user.id or user.role == ROLE_ADMIN)
            and contract.workflow_status == WF_WAITING_BUSINESS,
            "can_upload_version": user.role in (ROLE_BUSINESS, ROLE_ADMIN)
            and (contract.owner_id == user.id or user.role == ROLE_ADMIN)
            and contract.workflow_status == WF_WAITING_BUSINESS,
            "can_upload_attachment": user.role in (ROLE_BUSINESS, ROLE_ADMIN)
            and (contract.owner_id == user.id or user.role == ROLE_ADMIN),
            "can_view_internal_note": user.role in (ROLE_REVIEWER, ROLE_ADMIN),
            "can_delete": user.role == ROLE_ADMIN
            or (
                user.role == ROLE_BUSINESS
                and contract.owner_id == user.id
                and contract.workflow_status != WF_PASSED
                and contract.status != "ANALYZING"
            ),
            "last_reviewer_name": (
                review_payload(db, latest, user)["reviewer_name"] if latest else ""
            ),
        },
    }
