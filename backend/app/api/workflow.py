from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.api.dependencies import (
    DB,
    ApproverUser,
    CurrentUser,
    ModelSettings,
    ReviewerUser,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.workflow import (
    APPROVAL_STATES,
    CONCLUSION_LABELS,
    DECISION_LABELS,
    REVIEW_STATUS_SUBMITTED,
    ROLE_ADMIN,
    ROLE_APPROVER,
    ROLE_BUSINESS,
    ROLE_REVIEWER,
    WF_APPROVED,
    WF_IN_LEGAL_REVIEW,
    WF_ON_HOLD,
    WF_PENDING_APPROVAL,
    WF_PENDING_LEGAL,
    WF_REJECTED,
    WORKFLOW_LABELS,
)
from app.llm.factory import LLMFactory
from app.models import (
    Contract,
    ContractApproval,
    ContractAttachment,
    ContractReview,
    ContractVersion,
    RiskFinding,
)
from app.repositories.contracts import get_contract, serialize
from app.schemas.workflow import ApprovalInput, ReviewStart, ReviewSubmit
from app.services.audit import record_audit
from app.services.tasks import create_review_task
from app.services.upload import (
    read_upload,
    safe_upload_name,
    store_upload_bytes,
    validate_content,
    validate_upload_metadata,
)
from app.services.workflow import (
    apply_new_version,
    approval_payload,
    approve_contract,
    attachment_payload,
    claim_contract,
    enriched_contract,
    list_versions,
    open_review,
    release_contract,
    review_payload,
    start_review_round,
    submit_review,
    version_payload,
)

router = APIRouter(tags=["协同审核与审批"])


# --------------------------------------------------------------------------
# Shared pool and reviewer task board
# --------------------------------------------------------------------------
def contract_rows(db, user, filters, page: int, page_size: int):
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
    scope: str = Query("pool", pattern="^(pool|mine|reviewed|all)$"),
    q: str = Query("", max_length=100),
    contract_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = []
    if scope == "pool":
        filters += [Contract.workflow_status == WF_PENDING_LEGAL, Contract.claimed_by_id.is_(None)]
    elif scope == "mine":
        filters += [Contract.workflow_status == WF_IN_LEGAL_REVIEW, Contract.claimed_by_id == user.id]
    elif scope == "reviewed":
        reviewed = select(ContractReview.contract_id).where(
            ContractReview.reviewer_id == user.id,
            ContractReview.status == REVIEW_STATUS_SUBMITTED,
        )
        filters.append(Contract.id.in_(reviewed))
    elif user.role != ROLE_ADMIN:
        filters.append(Contract.workflow_status.in_(
            (WF_PENDING_LEGAL, WF_IN_LEGAL_REVIEW, WF_PENDING_APPROVAL, WF_APPROVED, WF_REJECTED, WF_ON_HOLD)
        ))
    if q:
        filters.append(Contract.name.contains(q, autoescape=True))
    if contract_type:
        filters.append(Contract.contract_type == contract_type)
    return contract_rows(db, user, filters, page, page_size)


@router.get("/workflow/summary")
def summary(db: DB, user: CurrentUser):
    def count(*filters) -> int:
        return int(db.scalar(select(func.count(Contract.id)).where(*filters)) or 0)

    data = {
        "role": user.role,
        "role_label": {
            "ADMIN": "超级管理员",
            "BUSINESS": "业务经办人",
            "REVIEWER": "法务审核员",
            "APPROVER": "合同审批人",
        }.get(user.role, user.role),
        "workflow": {
            key: count(Contract.workflow_status == key) for key in WORKFLOW_LABELS
        },
        "my_reviewing": count(
            Contract.claimed_by_id == user.id, Contract.workflow_status == WF_IN_LEGAL_REVIEW
        ),
        "my_documents": count(Contract.owner_id == user.id),
        "pending_approval": count(Contract.workflow_status.in_(APPROVAL_STATES)),
    }
    data["pool_size"] = count(
        Contract.workflow_status == WF_PENDING_LEGAL, Contract.claimed_by_id.is_(None)
    )
    return data


# --------------------------------------------------------------------------
# Claim / release
# --------------------------------------------------------------------------
@router.post("/contracts/{contract_id}/claim")
def claim(contract_id: int, request: Request, db: DB, user: ReviewerUser):
    contract = get_contract(db, contract_id, user)
    review = claim_contract(db, contract, user)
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
# Legal reviews (independent rounds)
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
    review = start_review_round(db, contract, user, body.internal_note)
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


# --------------------------------------------------------------------------
# Approval
# --------------------------------------------------------------------------
@router.get("/approvals/pending")
def pending_approvals(
    db: DB,
    user: ApproverUser,
    q: str = Query("", max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = [Contract.workflow_status.in_((WF_PENDING_APPROVAL, WF_ON_HOLD))]
    if q:
        filters.append(Contract.name.contains(q, autoescape=True))
    return contract_rows(db, user, filters, page, page_size)


@router.get("/approvals/history")
def approval_history(
    db: DB,
    user: ApproverUser,
    scope: str = Query("mine", pattern="^(mine|all)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = []
    if scope == "mine" or user.role != ROLE_ADMIN:
        filters.append(ContractApproval.approver_id == user.id)
    total = db.scalar(select(func.count(ContractApproval.id)).where(*filters)) or 0
    rows = db.execute(
        select(ContractApproval, Contract)
        .join(Contract, Contract.id == ContractApproval.contract_id)
        .where(*filters)
        .order_by(ContractApproval.decided_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for approval, contract in rows:
        item = approval_payload(db, approval)
        item["contract_name"] = contract.name
        item["contract_workflow"] = contract.workflow_status
        items.append(item)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/contracts/{contract_id}/approvals")
def contract_approvals(contract_id: int, db: DB, user: CurrentUser):
    contract = get_contract(db, contract_id, user)
    rows = db.scalars(
        select(ContractApproval)
        .where(ContractApproval.contract_id == contract.id)
        .order_by(ContractApproval.id.desc())
    )
    return [approval_payload(db, row) for row in rows]


@router.post("/contracts/{contract_id}/approvals", status_code=201)
def decide(
    contract_id: int,
    body: ApprovalInput,
    request: Request,
    db: DB,
    user: ApproverUser,
):
    contract = get_contract(db, contract_id, user)
    approval = approve_contract(
        db, contract, user, decision=body.decision, comment=body.comment
    )
    record_audit(
        db,
        user,
        "CONTRACT_APPROVE" if body.decision == "APPROVED" else "CONTRACT_APPROVAL_DECISION",
        target_type="contract",
        target_id=contract.id,
        detail={
            "decision": body.decision,
            "decision_label": DECISION_LABELS.get(body.decision, ""),
            "version": contract.version,
        },
        request=request,
    )
    db.commit()
    payload = approval_payload(db, approval)
    payload["workflow_status"] = contract.workflow_status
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
    config: ModelSettings,
    file: UploadFile = File(...),
    change_note: str = Form(""),
    name: str = Form(""),
    partner_name: str = Form(""),
    amount: str = Form(""),
    business_context: str = Form(""),
):
    if user.role not in (ROLE_ADMIN, ROLE_BUSINESS):
        raise AppError("FORBIDDEN", "只有业务经办人可以上传新版本", 403)
    contract = get_contract(db, contract_id, user)
    original, extension = validate_upload_metadata(file)
    data = await read_upload(file, get_settings().max_upload_size_mb * 1024 * 1024)
    validate_content(data, extension)
    stored, sha256, size = store_upload_bytes(data, extension)
    try:
        result = apply_new_version(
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
    db.commit()
    task, created = create_review_task(db, contract, LLMFactory.create(config))
    if created:
        request.app.state.task_runner.submit(contract.id, task.id)
    payload = version_payload(db, result.version)
    payload["workflow_status"] = contract.workflow_status
    payload["task"] = serialize(task)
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
    return {
        "contract": enriched_contract(db, contract),
        "open_review": review_payload(db, current, user) if current else None,
        "reviews": reviews,
        "approvals": [
            approval_payload(db, row)
            for row in db.scalars(
                select(ContractApproval)
                .where(ContractApproval.contract_id == contract.id)
                .order_by(ContractApproval.id.desc())
            )
        ],
        "versions": [version_payload(db, row) for row in list_versions(db, contract.id)],
        "permissions": {
            "can_claim": user.role in (ROLE_REVIEWER, ROLE_ADMIN)
            and contract.workflow_status in (WF_PENDING_LEGAL, WF_IN_LEGAL_REVIEW)
            and contract.claimed_by_id in (None, user.id),
            "can_submit_review": user.role in (ROLE_REVIEWER, ROLE_ADMIN)
            and contract.claimed_by_id == user.id,
            "can_rereview": user.role in (ROLE_REVIEWER, ROLE_ADMIN)
            and contract.workflow_status
            in (WF_PENDING_APPROVAL, WF_APPROVED, WF_REJECTED, WF_ON_HOLD),
            "can_approve": user.role in (ROLE_APPROVER, ROLE_ADMIN)
            and contract.workflow_status in (WF_PENDING_APPROVAL, WF_ON_HOLD),
            "can_upload_version": user.role in (ROLE_BUSINESS, ROLE_ADMIN)
            and (contract.owner_id == user.id or user.role == ROLE_ADMIN)
            and contract.workflow_status in ("REVISION_REQUIRED", WF_PENDING_LEGAL),
            "can_upload_attachment": user.role in (ROLE_BUSINESS, ROLE_ADMIN)
            and (contract.owner_id == user.id or user.role == ROLE_ADMIN),
            "can_view_internal_note": user.role in (ROLE_REVIEWER, ROLE_ADMIN),
            "can_delete": user.role == ROLE_ADMIN
            or (
                user.role == ROLE_BUSINESS
                and contract.owner_id == user.id
                and contract.workflow_status != WF_APPROVED
            ),
        },
    }
