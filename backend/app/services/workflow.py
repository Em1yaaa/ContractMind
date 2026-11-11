"""Enterprise contract collaboration workflow.

Covers the shared legal review pool, independent review rounds, version bumping,
final approval and the read-only projections used by the API layer.
"""

from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.workflow import (
    APPROVAL_STATES,
    CONCLUSION_LABELS,
    CONCLUSION_WORKFLOW,
    DECISION_LABELS,
    DECISION_WORKFLOW,
    REVIEW_STATUS_CLAIMED,
    REVIEW_STATUS_SUBMITTED,
    REVISABLE_STATES,
    ROLE_ADMIN,
    ROLE_APPROVER,
    ROLE_REVIEWER,
    WF_AI_PROCESSING,
    WF_IN_LEGAL_REVIEW,
    WF_ON_HOLD,
    WF_PENDING_APPROVAL,
    WF_PENDING_LEGAL,
    WORKFLOW_LABELS,
)
from app.models import Contract, ContractApproval, ContractAttachment, ContractReview, ContractVersion, User
from app.models.entities import utcnow
from app.services.timezone import project_isoformat

ACTIVE_REVIEW_STATES = (REVIEW_STATUS_CLAIMED,)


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
    names = user_names(db, {contract.owner_id, contract.claimed_by_id, contract.approved_by_id})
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
        "owner_id": contract.owner_id,
        "owner_name": names.get(contract.owner_id, ""),
        "claimed_by_id": contract.claimed_by_id,
        "claimed_by_name": names.get(contract.claimed_by_id or 0, ""),
        "claimed_at": iso(contract.claimed_at),
        "approved_by_id": contract.approved_by_id,
        "approved_by_name": names.get(contract.approved_by_id or 0, ""),
        "approved_at": iso(contract.approved_at),
        "created_at": iso(contract.created_at),
        "reviewed_at": iso(contract.reviewed_at),
        "warnings": contract.warnings,
    }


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
    # Internal legal notes are never exposed to the requester or the approver.
    if is_legal_staff(viewer):
        payload["internal_note"] = review.internal_note
    return payload


def approval_payload(db: Session, approval: ContractApproval) -> dict:
    names = user_names(db, {approval.approver_id})
    return {
        "id": approval.id,
        "contract_id": approval.contract_id,
        "contract_version": approval.contract_version,
        "review_id": approval.review_id,
        "approver_id": approval.approver_id,
        "approver_name": names.get(approval.approver_id or 0, ""),
        "decision": approval.decision,
        "decision_label": DECISION_LABELS.get(approval.decision, approval.decision),
        "comment": approval.comment,
        "decided_at": iso(approval.decided_at),
    }


def is_legal_staff(user: User | None) -> bool:
    return bool(user and user.role in (ROLE_REVIEWER, ROLE_ADMIN))


# --------------------------------------------------------------------------
# Shared pool / claim
# --------------------------------------------------------------------------
def max_round(db: Session, contract_id: int) -> int:
    return db.scalar(select(func.max(ContractReview.review_round)).where(
        ContractReview.contract_id == contract_id
    )) or 0


def open_review(db: Session, contract_id: int) -> ContractReview | None:
    return db.scalar(
        select(ContractReview)
        .where(
            ContractReview.contract_id == contract_id,
            ContractReview.status == REVIEW_STATUS_CLAIMED,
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
            "该合同已由其他审核员领取，可待其提交后发起复核",
            409,
        )
    if existing and existing.reviewer_id == user.id:
        return existing
    # Atomic claim: only one reviewer may take an unclaimed contract.
    claimed_at = utcnow()
    result = db.execute(
        update(Contract)
        .where(
            Contract.id == contract.id,
            Contract.claimed_by_id.is_(None),
            Contract.workflow_status.in_((WF_PENDING_LEGAL, WF_IN_LEGAL_REVIEW)),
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
        contract.workflow_status = WF_PENDING_LEGAL
    db.flush()


def start_review_round(db: Session, contract: Contract, user: User, note: str = "") -> ContractReview:
    """Open an additional review round on an already reviewed contract."""
    if user.role not in (ROLE_REVIEWER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有法务审核员可以发起复核", 403)
    if contract.workflow_status not in (
        WF_PENDING_APPROVAL,
        WF_IN_LEGAL_REVIEW,
        "APPROVED",
        "REJECTED",
        WF_ON_HOLD,
        WF_PENDING_LEGAL,
    ):
        raise AppError("REVIEW_STATE_INVALID", "当前流程状态不允许发起复核", 409)
    if contract.claimed_by_id and contract.claimed_by_id != user.id:
        raise AppError("REVIEW_CLAIMED", "该合同正由其他审核员处理", 409)
    if contract.workflow_status != WF_IN_LEGAL_REVIEW:
        contract.workflow_status = WF_IN_LEGAL_REVIEW
    contract.claimed_by_id = user.id
    contract.claimed_at = utcnow()
    review = ContractReview(
        contract_id=contract.id,
        contract_version=contract.version,
        review_round=max_round(db, contract.id) + 1,
        reviewer_id=user.id,
        ai_review_version=contract.review_version,
        status=REVIEW_STATUS_CLAIMED,
        claimed_at=utcnow(),
        opinion="",
        internal_note=note or "",
    )
    db.add(review)
    db.flush()
    return review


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
        raise AppError("REVIEW_VERSION_STALE", "合同已上传新版本，请重新领取后再审核", 409)
    if conclusion not in CONCLUSION_WORKFLOW:
        raise AppError("INVALID_CONCLUSION", "审核结论不合法", 422)
    if not opinion.strip():
        raise AppError("INVALID_REVIEW", "请填写审核意见", 422)

    review.conclusion = conclusion
    review.opinion = opinion.strip()
    review.internal_note = internal_note.strip()
    review.status = REVIEW_STATUS_SUBMITTED
    review.submitted_at = utcnow()
    contract.last_conclusion = conclusion
    contract.workflow_status = CONCLUSION_WORKFLOW[conclusion]
    contract.claimed_by_id = None
    contract.claimed_at = None
    db.flush()
    return review


# --------------------------------------------------------------------------
# Final approval
# --------------------------------------------------------------------------
def latest_legal_review(db: Session, contract: Contract) -> ContractReview | None:
    return db.scalar(
        select(ContractReview)
        .where(
            ContractReview.contract_id == contract.id,
            ContractReview.status == REVIEW_STATUS_SUBMITTED,
        )
        .order_by(ContractReview.review_round.desc())
    )


def approve_contract(
    db: Session, contract: Contract, user: User, *, decision: str, comment: str
) -> ContractApproval:
    if user.role not in (ROLE_APPROVER, ROLE_ADMIN):
        raise AppError("FORBIDDEN", "只有合同审批人可以执行审批", 403)
    if contract.workflow_status not in (WF_PENDING_APPROVAL, WF_ON_HOLD):
        raise AppError("APPROVAL_STATE_INVALID", "当前合同不在待审批状态", 409)
    if decision not in DECISION_WORKFLOW:
        raise AppError("INVALID_DECISION", "审批结论不合法", 422)
    review = latest_legal_review(db, contract)
    if not review or review.contract_version != contract.version:
        raise AppError("LEGAL_REVIEW_REQUIRED", "尚未完成本合同当前版本的法务审核", 409)
    approval = ContractApproval(
        contract_id=contract.id,
        contract_version=contract.version,
        review_id=review.id,
        approver_id=user.id,
        decision=decision,
        comment=comment.strip(),
        decided_at=utcnow(),
    )
    contract.workflow_status = DECISION_WORKFLOW[decision]
    contract.approved_by_id = user.id
    contract.approved_at = utcnow()
    if decision == "APPROVED":
        contract.approved_at = approval.decided_at
    db.add(approval)
    db.flush()
    return approval


# --------------------------------------------------------------------------
# Versions & attachments
# --------------------------------------------------------------------------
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


@dataclass
class NewVersionResult:
    version: ContractVersion
    contract: Contract


def apply_new_version(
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
) -> NewVersionResult:
    if user.role not in (ROLE_ADMIN,) and contract.owner_id != user.id:
        raise AppError("FORBIDDEN", "只能修改自己提交的合同", 403)
    if user.role not in (ROLE_ADMIN, "BUSINESS"):
        raise AppError("FORBIDDEN", "当前角色不能上传合同版本", 403)
    if contract.workflow_status not in REVISABLE_STATES:
        raise AppError(
            "VERSION_LOCKED",
            "当前流程状态不允许替换合同文件；已提交审批或已批准的版本需先退回或复核",
            409,
        )
    db.execute(
        update(ContractVersion)
        .where(ContractVersion.contract_id == contract.id, ContractVersion.is_current.is_(True))
        .values(is_current=False)
    )
    next_no = (db.scalar(select(func.max(ContractVersion.version_no)).where(
        ContractVersion.contract_id == contract.id
    )) or 0) + 1
    version = ContractVersion(
        contract_id=contract.id,
        version_no=next_no,
        stored_filename=stored,
        original_filename=original,
        file_type=extension,
        file_size=size,
        sha256=sha256,
        uploaded_by_id=user.id,
        change_note=note.strip(),
        is_current=True,
    )
    db.add(version)
    contract.version = next_no
    contract.stored_filename = stored
    contract.original_filename = original
    contract.file_type = extension
    contract.file_size = size
    contract.sha256 = sha256
    if name:
        contract.name = name.strip()[:255]
    if partner_name is not None:
        contract.partner_name = partner_name.strip()[:255]
    if amount is not None:
        contract.amount = amount.strip()[:80]
    if business_context is not None:
        contract.business_context = business_context.strip()
    contract.status = "UPLOADED"
    contract.workflow_status = WF_AI_PROCESSING
    contract.claimed_by_id = None
    contract.claimed_at = None
    contract.last_conclusion = None
    contract.approved_by_id = None
    contract.approved_at = None
    db.flush()
    return NewVersionResult(version=version, contract=contract)


def approval_visible_contract_ids(db: Session, user: User):
    """Ids of contracts the approver may read because of own/any approval history."""
    return select(ContractApproval.contract_id).where(
        ContractApproval.approver_id == user.id
    )


def pending_approval_query():
    return select(Contract).where(Contract.workflow_status.in_(APPROVAL_STATES))
