"""Legal review workflow without a separate approval role.

Reviewers either close the flow (PASS / REJECT) or send the contract back to the
business requester for coordination with the counterparty (REVISE /
SUPPLEMENT).  The requester then either agrees with the legal revision, uploads
the counterparty's new version, or asks legal for another pass.
"""

from dataclasses import dataclass

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.workflow import (
    BUSINESS_ACTION_STATES,
    CLAIMABLE_STATES,
    CONCLUSION_LABELS,
    CONCLUSION_WORKFLOW,
    RESP_AGREED,
    RESP_NEED_MORE,
    RESP_UPLOADED,
    RESPONSE_LABELS,
    REVIEW_STATUS_CLAIMED,
    REVIEW_STATUS_SUBMITTED,
    ROLE_ADMIN,
    ROLE_BUSINESS,
    ROLE_REVIEWER,
    VERSION_ORIGIN_BUSINESS,
    VERSION_ORIGIN_REVIEWER,
    WF_IN_LEGAL_REVIEW,
    WF_PENDING_LEGAL,
    WF_PENDING_REREVIEW,
    WORKFLOW_LABELS,
)
from app.models import (
    Contract,
    ContractAttachment,
    ContractBusinessResponse,
    ContractReview,
    ContractVersion,
    ReviewTask,
    User,
)
from app.models.entities import utcnow
from app.services.notifications import active_user_ids, notify
from app.services.timezone import project_isoformat


def iso(value):
    return project_isoformat(value) if value else None


def user_names(db: Session, ids: set[int]) -> dict[int, str]:
    ids = {int(i) for i in ids if i}
    if not ids:
        return {}
    rows = db.execute(select(User.id, User.display_name).where(User.id.in_(ids))).all()
    return {row[0]: row[1] for row in rows}


# --------------------------------------------------------------------------
# Projections
# --------------------------------------------------------------------------
def enriched_contract(db: Session, contract: Contract) -> dict:
    """Contract row plus the names the collaboration UI needs."""
    names = user_names(db, {contract.owner_id, contract.claimed_by_id})
    return {
        "id": contract.id,
        "name": contract.name,
        "original_filename": contract.original_filename,
        "file_type": contract.file_type,
        "file_size": contract.file_size,
        "sha256": contract.sha256,
        "status": contract.status,
        "workflow_status": contract.workflow_status,
        "workflow_label": WORKFLOW_LABELS.get(contract.workflow_status, contract.workflow_status),
        "version": contract.version,
        "review_version": contract.review_version,
        "contract_type": contract.contract_type,
        "risk_score": contract.risk_score,
        "last_conclusion": contract.last_conclusion,
        "last_conclusion_label": CONCLUSION_LABELS.get(
            contract.last_conclusion or "", contract.last_conclusion or ""
        ),
        "partner_name": contract.partner_name,
        "amount": contract.amount,
        "business_context": contract.business_context,
        "our_party_role": contract.our_party_role or "ANY",
        "owner_id": contract.owner_id,
        "owner_name": names.get(contract.owner_id, ""),
        "claimed_by_id": contract.claimed_by_id,
        "claimed_by_name": names.get(contract.claimed_by_id or 0, ""),
        "claimed_at": iso(contract.claimed_at),
        "created_at": iso(contract.created_at),
        "reviewed_at": iso(contract.reviewed_at),
        "warnings": contract.warnings,
    }


def is_legal_staff(user: User | None) -> bool:
    return bool(user and user.role in (ROLE_REVIEWER, ROLE_ADMIN))


def review_payload(db: Session, review: ContractReview, viewer: User | None) -> dict:
    names = user_names(db, {review.reviewer_id})
    payload = {
        "id": review.id,
        "contract_id": review.contract_id,
        "contract_version": review.contract_version,
        "review_round": review.review_round,
        "reviewer_id": review.reviewer_id,
        "reviewer_name": names.get(review.reviewer_id or 0, ""),
        "ai_review_version": review.ai_review_version,
        "status": review.status,
        "conclusion": review.conclusion,
        "conclusion_label": CONCLUSION_LABELS.get(review.conclusion or "", review.conclusion or ""),
        "opinion": review.opinion,
        "claimed_at": iso(review.claimed_at),
        "submitted_at": iso(review.submitted_at),
        "created_at": iso(review.created_at),
    }
    # Internal legal notes are never exposed to the business requester.
    if is_legal_staff(viewer):
        payload["internal_note"] = review.internal_note
    return payload


def response_payload(db: Session, response: ContractBusinessResponse) -> dict:
    names = user_names(db, {response.responded_by_id})
    return {
        "id": response.id,
        "contract_id": response.contract_id,
        "review_id": response.review_id,
        "contract_version": response.contract_version,
        "responded_by_id": response.responded_by_id,
        "responded_by_name": names.get(response.responded_by_id or 0, ""),
        "decision": response.decision,
        "decision_label": RESPONSE_LABELS.get(response.decision, response.decision),
        "comment": response.comment,
        "created_at": iso(response.created_at),
    }


def version_payload(db: Session, version: ContractVersion) -> dict:
    names = user_names(db, {version.uploaded_by_id})
    return {
        "id": version.id,
        "contract_id": version.contract_id,
        "version_no": version.version_no,
        "original_filename": version.original_filename,
        "file_type": version.file_type,
        "file_size": version.file_size,
        "sha256": version.sha256,
        "uploaded_by_id": version.uploaded_by_id,
        "uploaded_by_name": names.get(version.uploaded_by_id or 0, ""),
        "change_note": version.change_note,
        "origin": version.origin or VERSION_ORIGIN_BUSINESS,
        "origin_label": {
            VERSION_ORIGIN_BUSINESS: "业务上传",
            VERSION_ORIGIN_REVIEWER: "法务修订稿",
            "MIGRATION": "历史版本",
        }.get(version.origin or VERSION_ORIGIN_BUSINESS, version.origin or ""),
        "is_current": version.is_current,
        "created_at": iso(version.created_at),
    }


def attachment_payload(db: Session, attachment: ContractAttachment) -> dict:
    names = user_names(db, {attachment.uploaded_by_id})
    return {
        "id": attachment.id,
        "contract_id": attachment.contract_id,
        "version_no": attachment.version_no,
        "original_filename": attachment.original_filename,
        "file_type": attachment.file_type,
        "file_size": attachment.file_size,
        "note": attachment.note,
        "uploaded_by_id": attachment.uploaded_by_id,
        "uploaded_by_name": names.get(attachment.uploaded_by_id or 0, ""),
        "created_at": iso(attachment.created_at),
    }


def list_versions(db: Session, contract_id: int) -> list[ContractVersion]:
    return list(
        db.scalars(
            select(ContractVersion)
            .where(ContractVersion.contract_id == contract_id)
            .order_by(ContractVersion.version_no.desc())
        )
    )


# --------------------------------------------------------------------------
# Shared pool / claim
# --------------------------------------------------------------------------
def max_round(db: Session, contract_id: int) -> int:
    return db.scalar(
        select(func.max(ContractReview.review_round)).where(
            ContractReview.contract_id == contract_id
        )
    ) or 0


def open_review(db: Session, contract_id: int) -> ContractReview | None:
    return db.scalar(
        select(ContractReview)
        .where(
            ContractReview.contract_id == contract_id,
            ContractReview.status == REVIEW_STATUS_CLAIMED,
        )
        .order_by(ContractReview.review_round.desc())
    )


def latest_submitted_review(db: Session, contract: Contract) -> ContractReview | None:
    return db.scalar(
        select(ContractReview)
        .where(
            ContractReview.contract_id == contract.id,
            ContractReview.status == REVIEW_STATUS_SUBMITTED,
        )
        .order_by(ContractReview.review_round.desc())
    )


def claim_contract(db: Session, contract: Contract, user: User) -> ContractReview:
    if user.role not in (ROLE_REVIEWER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有法务审核员可以领取合同", 403)
    existing = open_review(db, contract.id)
    if existing and existing.reviewer_id not in (user.id, None):
        raise AppError(
            "REVIEW_CLAIMED",
            "该合同正由其他审核员处理，可待其提交后查看或复核",
            409,
        )
    if existing and existing.reviewer_id == user.id:
        return existing
    if contract.workflow_status not in CLAIMABLE_STATES:
        raise AppError("REVIEW_CLAIM_FAILED", "当前流程状态不可领取", 409)
    claimed_at = utcnow()
    result = db.execute(
        update(Contract)
        .where(
            Contract.id == contract.id,
            or_(Contract.claimed_by_id.is_(None), Contract.claimed_by_id == user.id),
            Contract.workflow_status.in_(CLAIMABLE_STATES),
        )
        .values(
            claimed_by_id=user.id,
            claimed_at=claimed_at,
            workflow_status=WF_IN_LEGAL_REVIEW,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise AppError("REVIEW_CLAIM_FAILED", "合同已被领取或当前状态不可领取", 409)
    db.refresh(contract)
    review = ContractReview(
        contract_id=contract.id,
        contract_version=contract.version,
        review_round=max_round(db, contract.id) + 1,
        reviewer_id=user.id,
        ai_review_version=contract.review_version,
        status=REVIEW_STATUS_CLAIMED,
        claimed_at=claimed_at,
    )
    db.add(review)
    db.flush()
    return review


def release_contract(db: Session, contract: Contract, user: User) -> None:
    if user.role != ROLE_ADMIN and contract.claimed_by_id != user.id:
        raise AppError("FORBIDDEN", "只能释放自己领取的合同", 403)
    review = open_review(db, contract.id)
    if review and review.reviewer_id == contract.claimed_by_id:
        db.delete(review)
    contract.claimed_by_id = None
    contract.claimed_at = None
    if contract.workflow_status == WF_IN_LEGAL_REVIEW:
        contract.workflow_status = (
            WF_PENDING_REREVIEW if latest_submitted_review(db, contract) else WF_PENDING_LEGAL
        )
    db.flush()


# --------------------------------------------------------------------------
# Legal revision draft (uploaded by the reviewer)
# --------------------------------------------------------------------------
@dataclass
class NewVersionResult:
    version: ContractVersion
    contract: Contract


def _next_version_no(db: Session, contract_id: int) -> int:
    return (
        db.scalar(
            select(func.max(ContractVersion.version_no)).where(
                ContractVersion.contract_id == contract_id
            )
        )
        or 0
    ) + 1


def _store_version(
    db: Session,
    contract: Contract,
    user: User,
    *,
    original: str,
    stored: str,
    extension: str,
    size: int,
    sha256: str,
    note: str,
    origin: str,
) -> ContractVersion:
    db.execute(
        update(ContractVersion)
        .where(ContractVersion.contract_id == contract.id, ContractVersion.is_current.is_(True))
        .values(is_current=False)
    )
    version = ContractVersion(
        contract_id=contract.id,
        version_no=_next_version_no(db, contract.id),
        stored_filename=stored,
        original_filename=original,
        file_type=extension,
        file_size=size,
        sha256=sha256,
        uploaded_by_id=user.id,
        change_note=note.strip(),
        origin=origin,
        is_current=True,
    )
    db.add(version)
    contract.version = version.version_no
    contract.stored_filename = stored
    contract.original_filename = original
    contract.file_type = extension
    contract.file_size = size
    contract.sha256 = sha256
    db.flush()
    return version


def upload_legal_revision(
    db: Session,
    contract: Contract,
    user: User,
    *,
    original: str,
    stored: str,
    extension: str,
    size: int,
    sha256: str,
    note: str,
) -> ContractVersion:
    """Reviewer uploads a legal revision draft; the flow stays in legal review."""
    if user.role not in (ROLE_REVIEWER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有法务审核员可以上传修订稿", 403)
    if contract.claimed_by_id not in (user.id, None) and user.role != ROLE_ADMIN:
        raise AppError("FORBIDDEN", "该合同由其他审核员领取", 403)
    if contract.workflow_status != WF_IN_LEGAL_REVIEW:
        raise AppError("VERSION_LOCKED", "只有审核中的合同可以上传法务修订稿", 409)
    version = _store_version(
        db,
        contract,
        user,
        original=original,
        stored=stored,
        extension=extension,
        size=size,
        sha256=sha256,
        note=note or "法务修订稿",
        origin=VERSION_ORIGIN_REVIEWER,
    )
    # The revision belongs to the running review round, so keep them aligned.
    review = open_review(db, contract.id)
    if review:
        review.contract_version = version.version_no
    db.flush()
    return version


def apply_business_version(
    db: Session,
    contract: Contract,
    user: User,
    *,
    original: str,
    stored: str,
    extension: str,
    size: int,
    sha256: str,
    note: str,
    name: str | None = None,
    partner_name: str | None = None,
    amount: str | None = None,
    business_context: str | None = None,
    our_party_role: str | None = None,
    requires_rereview: bool = False,
) -> NewVersionResult:
    """Requester uploads a version (first submission, counterparty revision, ...)."""
    if user.role not in (ROLE_ADMIN, ROLE_BUSINESS):
        raise AppError("FORBIDDEN", "当前角色不能上传合同版本", 403)
    if user.role == ROLE_BUSINESS and contract.owner_id != user.id:
        raise AppError("FORBIDDEN", "只能修改自己提交的合同", 403)
    if contract.workflow_status == "PASSED":
        raise AppError("VERSION_LOCKED", "审核已通过的合同不能替换文件", 409)
    version = _store_version(
        db,
        contract,
        user,
        original=original,
        stored=stored,
        extension=extension,
        size=size,
        sha256=sha256,
        note=note,
        origin=VERSION_ORIGIN_BUSINESS,
    )
    if name:
        contract.name = name.strip()[:255]
    if partner_name is not None:
        contract.partner_name = partner_name.strip()[:255]
    if amount is not None:
        contract.amount = amount.strip()[:80]
    if business_context is not None:
        contract.business_context = business_context.strip()
    if our_party_role:
        contract.our_party_role = our_party_role.strip().upper()[:20]
    contract.status = "UPLOADED"
    contract.workflow_status = WF_PENDING_REREVIEW if requires_rereview else WF_PENDING_LEGAL
    contract.ai_review_target = WF_PENDING_REREVIEW if requires_rereview else WF_PENDING_LEGAL
    # Keep the reviewer who handled the previous round. A new version returns to
    # the same owner; only an explicit release or PASS/REJECT clears the claim.
    if not requires_rereview:
        contract.last_conclusion = None
    db.flush()
    return NewVersionResult(version=version, contract=contract)


def rename_contract_version(
    db: Session,
    contract: Contract,
    user: User,
    *,
    original: str,
    stored: str,
    extension: str,
    size: int,
    sha256: str,
) -> ContractVersion:
    return _store_version(
        db,
        contract,
        user,
        original=original,
        stored=stored,
        extension=extension,
        size=size,
        sha256=sha256,
        note="首次上传",
        origin=VERSION_ORIGIN_BUSINESS,
    )


# --------------------------------------------------------------------------
# Legal review submission
# --------------------------------------------------------------------------
def submit_review(
    db: Session,
    contract: Contract,
    review: ContractReview,
    user: User,
    *,
    conclusion: str,
    opinion: str,
    internal_note: str = "",
) -> ContractReview:
    if user.role not in (ROLE_REVIEWER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有法务审核员可以提交审核结论", 403)
    if review.contract_id != contract.id:
        raise AppError("NOT_FOUND", "审核记录不存在", 404)
    if review.status == REVIEW_STATUS_SUBMITTED:
        raise AppError("REVIEW_ALREADY_SUBMITTED", "该审核记录已提交，不能覆盖", 409)
    if review.reviewer_id != user.id and user.role != ROLE_ADMIN:
        raise AppError("FORBIDDEN", "只能提交自己领取的审核记录", 403)
    if review.contract_version != contract.version:
        raise AppError("REVIEW_VERSION_STALE", "合同已上传新版本，请继续复审后再提交", 409)
    if conclusion not in CONCLUSION_WORKFLOW:
        raise AppError("INVALID_CONCLUSION", "审核结论不合法", 422)
    if not opinion.strip():
        raise AppError("INVALID_REVIEW", "请填写审核意见", 422)
    latest_task = db.scalar(
        select(ReviewTask)
        .where(
            ReviewTask.contract_id == contract.id,
            ReviewTask.review_version == contract.review_version,
        )
        .order_by(ReviewTask.id.desc())
    )
    if latest_task is None:
        raise AppError("AI_NOT_STARTED", "该版本尚未执行 AI 预审，请先开始预审", 409)
    if latest_task.status in ("PENDING", "RUNNING"):
        raise AppError("AI_RUNNING", "AI 预审仍在进行，请等待完成后再提交结论", 409)

    review.conclusion = conclusion
    review.opinion = opinion.strip()
    review.internal_note = internal_note.strip()
    review.status = REVIEW_STATUS_SUBMITTED
    review.submitted_at = utcnow()
    contract.last_conclusion = conclusion
    contract.workflow_status = CONCLUSION_WORKFLOW[conclusion]
    if conclusion in ("PASS", "REJECT"):
        contract.claimed_by_id = None
        contract.claimed_at = None
    if conclusion in ("REVISE", "SUPPLEMENT"):
        # The requester may only read suggestions the reviewer has confirmed.
        from app.services.suggestions import publish_suggestions

        publish_suggestions(db, contract, user, review_version=review.contract_version)
    titles = {
        "PASS": "合同审核通过",
        "REJECT": "合同不予签署",
        "REVISE": "合同需要修改",
        "SUPPLEMENT": "合同需要补充材料",
    }
    if contract.owner_id and contract.owner_id != user.id:
        notify(
            db,
            [contract.owner_id],
            type={
                "PASS": "CONTRACT_PASSED",
                "REJECT": "CONTRACT_REJECTED",
                "REVISE": "CONTRACT_REVISION_REQUIRED",
                "SUPPLEMENT": "CONTRACT_SUPPLEMENT_REQUIRED",
            }[conclusion],
            title=f"{titles[conclusion]}：{contract.name}",
            body=review.opinion[:500],
            contract_id=contract.id,
            actor=user,
        )
    db.flush()
    return review


# --------------------------------------------------------------------------
# Business coordination response
# --------------------------------------------------------------------------
def ensure_business_can_respond(
    db: Session, contract: Contract, user: User, decision: str
) -> ContractReview | None:
    """Validate the requester, workflow state and decision before any file work."""
    if user.role not in (ROLE_BUSINESS, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有业务经办人可以反馈协商结果", 403)
    if user.role == ROLE_BUSINESS and contract.owner_id != user.id:
        raise AppError("FORBIDDEN", "只能处理自己提交的合同", 403)
    if contract.workflow_status not in BUSINESS_ACTION_STATES:
        raise AppError("BUSINESS_STATE_INVALID", "当前合同不在待业务协调状态", 409)
    if decision not in (RESP_AGREED, RESP_UPLOADED, RESP_NEED_MORE):
        raise AppError("INVALID_RESPONSE", "协商结果不合法", 422)
    return latest_submitted_review(db, contract)


def business_response(
    db: Session,
    contract: Contract,
    user: User,
    *,
    decision: str,
    comment: str,
    version: ContractVersion | None = None,
    last_review: ContractReview | None = None,
) -> ContractBusinessResponse:
    if last_review is None:
        last_review = ensure_business_can_respond(db, contract, user, decision)
    if decision == RESP_UPLOADED and version is None:
        raise AppError("INVALID_RESPONSE", "请上传对方返回的合同版本", 422)

    response = ContractBusinessResponse(
        contract_id=contract.id,
        review_id=last_review.id if last_review else None,
        contract_version=contract.version,
        responded_by_id=user.id,
        decision=decision,
        comment=comment.strip(),
    )
    db.add(response)

    if decision == RESP_AGREED:
        contract.workflow_status = WF_PENDING_REREVIEW
    elif decision == RESP_UPLOADED:
        # The new version waits for the same reviewer to continue; ownership is
        # intentionally not cleared so no re-claim is required.
        contract.workflow_status = WF_PENDING_REREVIEW
    else:  # RESP_NEED_MORE -> back to the reviewer who issued the revision
        reviewer_id = last_review.reviewer_id if last_review else None
        if reviewer_id:
            contract.workflow_status = WF_IN_LEGAL_REVIEW
            contract.claimed_by_id = reviewer_id
            contract.claimed_at = utcnow()
            db.add(
                ContractReview(
                    contract_id=contract.id,
                    contract_version=contract.version,
                    review_round=max_round(db, contract.id) + 1,
                    reviewer_id=reviewer_id,
                    ai_review_version=contract.review_version,
                    status=REVIEW_STATUS_CLAIMED,
                    claimed_at=utcnow(),
                    internal_note="业务反馈仍需修改，继续判断",
                )
            )
        else:
            contract.workflow_status = WF_PENDING_LEGAL
            contract.claimed_by_id = None
            contract.claimed_at = None
    response_titles = {
        RESP_AGREED: ("BUSINESS_AGREED", "业务确认协商一致，待复审"),
        RESP_UPLOADED: ("BUSINESS_UPLOADED", "业务上传对方版本，待复审"),
        RESP_NEED_MORE: ("BUSINESS_NEED_MORE", "业务反馈仍需修改"),
    }
    kind, title = response_titles.get(decision, ("BUSINESS_RESPONSE", "业务协商反馈"))
    reviewers = active_user_ids(db, (ROLE_REVIEWER,))
    if decision == RESP_NEED_MORE and last_review and last_review.reviewer_id:
        reviewers = [last_review.reviewer_id]
    notify(
        db,
        reviewers,
        type=kind,
        title=f"{title}：{contract.name}",
        body=comment[:500],
        contract_id=contract.id,
        actor=user,
    )
    db.flush()
    return response
