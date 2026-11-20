"""Roles, contract workflow states and transition helpers.

The existing ``Contract.status`` column keeps describing the AI/technical state
(UPLOADED / PARSING / PARSED / ANALYZING / COMPLETED / FAILED).  The business
process lives in ``Contract.workflow_status`` so the AI pipeline and existing
API consumers keep working unchanged.

Flow (no approval role):
    upload -> AI_PROCESSING -> PENDING_LEGAL
      -> IN_LEGAL_REVIEW (reviewer claims)
          PASS      -> PASSED              (流程结束，进入签署/用印)
          REJECT    -> REJECTED            (不予签署，流程终止)
          REVISE    -> WAITING_BUSINESS    (退回业务与对方协商)
    WAITING_BUSINESS
      -> 协商一致 / 上传对方新版本 -> PENDING_REREVIEW
      -> 仍需修改                 -> IN_LEGAL_REVIEW (同一审核员继续判断)
    PENDING_REREVIEW -> PASS -> PASSED / REVISE -> WAITING_BUSINESS
"""

ROLE_ADMIN = "ADMIN"
ROLE_BUSINESS = "BUSINESS"
ROLE_REVIEWER = "REVIEWER"

ROLES = (ROLE_ADMIN, ROLE_BUSINESS, ROLE_REVIEWER)
ROLE_LABELS = {
    ROLE_ADMIN: "超级管理员",
    ROLE_BUSINESS: "业务经办人",
    ROLE_REVIEWER: "法务审核员",
}

# Business workflow states -------------------------------------------------
WF_DRAFT = "DRAFT"
WF_AI_PROCESSING = "AI_PROCESSING"
WF_PENDING_LEGAL = "PENDING_LEGAL"
WF_IN_LEGAL_REVIEW = "IN_LEGAL_REVIEW"
WF_WAITING_BUSINESS = "WAITING_BUSINESS"
WF_PENDING_REREVIEW = "PENDING_REREVIEW"
WF_PASSED = "PASSED"
WF_REJECTED = "REJECTED"
WF_FAILED = "FAILED"

WORKFLOW_STATES = (
    WF_DRAFT,
    WF_AI_PROCESSING,
    WF_PENDING_LEGAL,
    WF_IN_LEGAL_REVIEW,
    WF_WAITING_BUSINESS,
    WF_PENDING_REREVIEW,
    WF_PASSED,
    WF_REJECTED,
    WF_FAILED,
)
WORKFLOW_LABELS = {
    WF_DRAFT: "草稿",
    WF_AI_PROCESSING: "AI 预审中",
    WF_PENDING_LEGAL: "待法务审核",
    WF_IN_LEGAL_REVIEW: "法务审核中",
    WF_WAITING_BUSINESS: "待业务协调",
    WF_PENDING_REREVIEW: "待复审",
    WF_PASSED: "审核通过",
    WF_REJECTED: "不予签署",
    WF_FAILED: "AI 分析失败",
}

#: Contracts a reviewer may claim (first review or re-review).
CLAIMABLE_STATES = (WF_PENDING_LEGAL, WF_PENDING_REREVIEW)
#: Contracts waiting for the business requester to coordinate with the counterparty.
BUSINESS_ACTION_STATES = (WF_WAITING_BUSINESS,)
#: Terminal states: the legal workflow is finished.
TERMINAL_STATES = (WF_PASSED, WF_REJECTED)
#: Business may upload a new version while coordinating with the counterparty.
REVISABLE_STATES = (WF_WAITING_BUSINESS, WF_PENDING_LEGAL)

# Review conclusions -------------------------------------------------------
CONCL_PASS = "PASS"  # 无需修改，审核通过（流程结束）
CONCL_REVISE = "REVISE"  # 需要修改，返回业务协调
CONCL_SUPPLEMENT = "SUPPLEMENT"  # 需补充材料，返回业务协调
CONCL_REJECT = "REJECT"  # 不建议签署（流程终止）
REVIEW_CONCLUSIONS = (CONCL_PASS, CONCL_REVISE, CONCL_SUPPLEMENT, CONCL_REJECT)
CONCLUSION_LABELS = {
    CONCL_PASS: "无需修改，审核通过",
    CONCL_REVISE: "需要修改，返回业务协调",
    CONCL_SUPPLEMENT: "需要补充材料",
    CONCL_REJECT: "不建议签署",
}
CONCLUSION_WORKFLOW = {
    CONCL_PASS: WF_PASSED,
    CONCL_REJECT: WF_REJECTED,
    CONCL_REVISE: WF_WAITING_BUSINESS,
    CONCL_SUPPLEMENT: WF_WAITING_BUSINESS,
}

REVIEW_STATUS_CLAIMED = "CLAIMED"
REVIEW_STATUS_SUBMITTED = "SUBMITTED"
REVIEW_STATUSES = (REVIEW_STATUS_CLAIMED, REVIEW_STATUS_SUBMITTED)

# Business responses to a legal revision -----------------------------------
RESP_AGREED = "AGREED"  # 协商一致，直接采用法务修订稿
RESP_UPLOADED = "UPLOADED"  # 对方返回修改后的合同，已上传新版本
RESP_NEED_MORE = "NEED_MORE"  # 仍需修改，返回法务继续判断
BUSINESS_RESPONSES = (RESP_AGREED, RESP_UPLOADED, RESP_NEED_MORE)
RESPONSE_LABELS = {
    RESP_AGREED: "协商一致，采用法务修订稿",
    RESP_UPLOADED: "已上传对方返回的修改版本",
    RESP_NEED_MORE: "仍需修改，退回法务判断",
}

# Version origins ----------------------------------------------------------
VERSION_ORIGIN_BUSINESS = "BUSINESS"
VERSION_ORIGIN_REVIEWER = "REVIEWER"
VERSION_ORIGIN_MIGRATION = "MIGRATION"
VERSION_ORIGINS = (VERSION_ORIGIN_BUSINESS, VERSION_ORIGIN_REVIEWER, VERSION_ORIGIN_MIGRATION)


def label_of_workflow(state: str | None) -> str:
    return WORKFLOW_LABELS.get(state or "", state or "未开始")


def derives_initial_workflow(technical_status: str | None) -> str:
    """Map a legacy AI status onto the workflow column (used by migration/tests)."""
    if technical_status == "COMPLETED":
        return WF_PENDING_LEGAL
    if technical_status == "FAILED":
        return WF_FAILED
    return WF_AI_PROCESSING
