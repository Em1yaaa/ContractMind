"""Roles, contract workflow states and transition helpers.

The existing ``Contract.status`` column keeps describing the AI/technical state
(UPLOADED / PARSING / PARSED / ANALYZING / COMPLETED / FAILED).  The business
process introduced here lives in ``Contract.workflow_status`` so that existing
pipelines, dashboards, API clients and tests keep working unchanged.
"""

ROLE_ADMIN = "ADMIN"
ROLE_BUSINESS = "BUSINESS"
ROLE_REVIEWER = "REVIEWER"
ROLE_APPROVER = "APPROVER"

ROLES = (ROLE_ADMIN, ROLE_BUSINESS, ROLE_REVIEWER, ROLE_APPROVER)
ROLE_LABELS = {
    ROLE_ADMIN: "超级管理员",
    ROLE_BUSINESS: "业务经办人",
    ROLE_REVIEWER: "法务审核员",
    ROLE_APPROVER: "合同审批人",
}

# Business workflow states -------------------------------------------------
WF_DRAFT = "DRAFT"
WF_AI_PROCESSING = "AI_PROCESSING"
WF_PENDING_LEGAL = "PENDING_LEGAL"
WF_IN_LEGAL_REVIEW = "IN_LEGAL_REVIEW"
WF_PENDING_APPROVAL = "PENDING_APPROVAL"
WF_REVISION_REQUIRED = "REVISION_REQUIRED"
WF_APPROVED = "APPROVED"
WF_REJECTED = "REJECTED"
WF_ON_HOLD = "ON_HOLD"
WF_FAILED = "FAILED"

WORKFLOW_STATES = (
    WF_DRAFT,
    WF_AI_PROCESSING,
    WF_PENDING_LEGAL,
    WF_IN_LEGAL_REVIEW,
    WF_PENDING_APPROVAL,
    WF_REVISION_REQUIRED,
    WF_APPROVED,
    WF_REJECTED,
    WF_ON_HOLD,
    WF_FAILED,
)
WORKFLOW_LABELS = {
    WF_DRAFT: "草稿",
    WF_AI_PROCESSING: "AI 预审中",
    WF_PENDING_LEGAL: "待法务审核",
    WF_IN_LEGAL_REVIEW: "法务审核中",
    WF_PENDING_APPROVAL: "待审批",
    WF_REVISION_REQUIRED: "退回修改",
    WF_APPROVED: "已批准",
    WF_REJECTED: "不予批准",
    WF_ON_HOLD: "暂缓处理",
    WF_FAILED: "AI 分析失败",
}

#: The AI pipeline result is ready but legal review has not started yet.
POOL_STATES = (WF_PENDING_LEGAL,)
#: The contract waits for final approval.
APPROVAL_STATES = (WF_PENDING_APPROVAL,)
#: Business may upload a revised version and re-enter the workflow.
REVISABLE_STATES = (WF_REVISION_REQUIRED, WF_PENDING_LEGAL)

# Review conclusions -------------------------------------------------------
CONCL_PASS = "PASS"  # 无需修改，建议通过
CONCL_REVISE = "REVISE"  # 需要修改，退回业务经办人
CONCL_SUPPLEMENT = "SUPPLEMENT"  # 需要补充材料
CONCL_REJECT = "REJECT"  # 不建议签署，提交审批人处理
REVIEW_CONCLUSIONS = (CONCL_PASS, CONCL_REVISE, CONCL_SUPPLEMENT, CONCL_REJECT)
CONCLUSION_LABELS = {
    CONCL_PASS: "无需修改，建议通过",
    CONCL_REVISE: "需要修改，退回经办人",
    CONCL_SUPPLEMENT: "需要补充材料",
    CONCL_REJECT: "不建议签署，提交审批人",
}
CONCLUSION_WORKFLOW = {
    CONCL_PASS: WF_PENDING_APPROVAL,
    CONCL_REJECT: WF_PENDING_APPROVAL,
    CONCL_REVISE: WF_REVISION_REQUIRED,
    CONCL_SUPPLEMENT: WF_REVISION_REQUIRED,
}

REVIEW_STATUS_CLAIMED = "CLAIMED"
REVIEW_STATUS_SUBMITTED = "SUBMITTED"
REVIEW_STATUSES = (REVIEW_STATUS_CLAIMED, REVIEW_STATUS_SUBMITTED)

# Approval decisions -------------------------------------------------------
DECISION_APPROVED = "APPROVED"
DECISION_RETURNED = "RETURNED"
DECISION_REJECTED = "REJECTED"
DECISION_ON_HOLD = "ON_HOLD"
APPROVAL_DECISIONS = (
    DECISION_APPROVED,
    DECISION_RETURNED,
    DECISION_REJECTED,
    DECISION_ON_HOLD,
)
DECISION_LABELS = {
    DECISION_APPROVED: "批准",
    DECISION_RETURNED: "退回修改",
    DECISION_REJECTED: "不予批准",
    DECISION_ON_HOLD: "暂缓处理",
}
DECISION_WORKFLOW = {
    DECISION_APPROVED: WF_APPROVED,
    DECISION_RETURNED: WF_REVISION_REQUIRED,
    DECISION_REJECTED: WF_REJECTED,
    DECISION_ON_HOLD: WF_ON_HOLD,
}


def label_of_workflow(state: str | None) -> str:
    return WORKFLOW_LABELS.get(state or "", state or "未开始")


def derives_initial_workflow(technical_status: str | None) -> str:
    """Map a legacy AI status onto the workflow column (used by migration/tests)."""
    if technical_status == "COMPLETED":
        return WF_PENDING_LEGAL
    if technical_status == "FAILED":
        return WF_FAILED
    return WF_AI_PROCESSING
