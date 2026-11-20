from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.core.database import Base

Text = Text().with_variant(LONGTEXT(), "mysql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Entity(Base):
    __abstract__ = True
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    @declared_attr.directive
    def __table_args__(cls) -> dict:
        return {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


class User(Entity):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20), default="REVIEWER")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)


class RevokedToken(Entity):
    __tablename__ = "revoked_tokens"
    jti: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class ContractType(Entity):
    __tablename__ = "contract_types"
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))


class Contract(Entity):
    __tablename__ = "contracts"
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(100), unique=True)
    file_type: Mapped[str] = mapped_column(String(12))
    file_size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), default="UPLOADED", index=True)
    contract_type: Mapped[str] = mapped_column(String(40), default="OTHER", index=True)
    classification: Mapped[dict] = mapped_column(JSON, default=dict)
    normalized_text: Mapped[str] = mapped_column(Text, default="")
    review_version: Mapped[int] = mapped_column(Integer, default=0)
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Enterprise collaboration workflow (kept separate from the AI ``status``).
    version: Mapped[int] = mapped_column(Integer, default=1, index=True)
    workflow_status: Mapped[str] = mapped_column(
        String(30), default="AI_PROCESSING", index=True
    )
    partner_name: Mapped[str] = mapped_column(String(255), default="")
    amount: Mapped[str] = mapped_column(String(80), default="")
    business_context: Mapped[str] = mapped_column(Text, default="")
    #: Contracting party role of our company (BUYER / SUPPLIER / ... / ANY).
    our_party_role: Mapped[str] = mapped_column(String(20), default="ANY")
    claimed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_conclusion: Mapped[str | None] = mapped_column(String(20))
    #: Workflow state to enter once the running AI analysis finishes.
    ai_review_target: Mapped[str] = mapped_column(String(30), default="PENDING_LEGAL")


class Versioned(Entity):
    __abstract__ = True
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    review_version: Mapped[int] = mapped_column(Integer, default=1, index=True)


class ContractVersion(Entity):
    """Immutable snapshot of every uploaded business version (V1, V2, ...)."""

    __tablename__ = "contract_versions"
    contract_id: Mapped[int] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    stored_filename: Mapped[str] = mapped_column(String(100))
    original_filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(12))
    file_size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    change_note: Mapped[str] = mapped_column(Text, default="")
    # BUSINESS (requester) / REVIEWER (legal revision draft) / MIGRATION (backfill)
    origin: Mapped[str] = mapped_column(String(20), default="BUSINESS")
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (
        UniqueConstraint("contract_id", "version_no"),
        {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )


class ContractAttachment(Entity):
    """Business background material attached by the contract owner."""

    __tablename__ = "contract_attachments"
    contract_id: Mapped[int] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(100))
    file_type: Mapped[str] = mapped_column(String(12))
    file_size: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(String(255), default="")


class ContractReview(Entity):
    """One independent legal review round; rounds never overwrite each other."""

    __tablename__ = "contract_reviews"
    contract_id: Mapped[int] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    contract_version: Mapped[int] = mapped_column(Integer, default=1, index=True)
    review_round: Mapped[int] = mapped_column(Integer, default=1)
    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    ai_review_version: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="CLAIMED", index=True)
    conclusion: Mapped[str | None] = mapped_column(String(20))
    opinion: Mapped[str] = mapped_column(Text, default="")
    internal_note: Mapped[str] = mapped_column(Text, default="")
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    __table_args__ = (
        UniqueConstraint("contract_id", "review_round"),
        {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )


class RiskSuggestion(Entity):
    """Enterprise risk-treatment suggestion (admin-managed policy library)."""

    __tablename__ = "risk_suggestions"
    risk_type: Mapped[str] = mapped_column(String(80), index=True)
    applicable_contract_types: Mapped[list] = mapped_column(JSON, default=list)
    #: BUYER / SUPPLIER / LESSOR / LESSEE / EMPLOYER / EMPLOYEE / ANY
    party_role: Mapped[str] = mapped_column(String(20), default="ANY")
    condition_text: Mapped[str] = mapped_column(Text, default="")
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    recommended_action: Mapped[str] = mapped_column(String(60), default="REPLACE")
    template_text: Mapped[str] = mapped_column(Text)
    alternatives: Mapped[list] = mapped_column(JSON, default=list)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)
    standard_clause_id: Mapped[int | None] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="SET NULL")
    )
    priority: Mapped[int] = mapped_column(Integer, default=50)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class ContractRiskSuggestion(Versioned):
    """Per-risk suggestion instance: enterprise match + AI adjustment + reviewer decision."""

    __tablename__ = "contract_risk_suggestions"
    risk_finding_id: Mapped[int | None] = mapped_column(
        ForeignKey("risk_findings.id", ondelete="SET NULL"), index=True
    )
    risk_type: Mapped[str] = mapped_column(String(80), index=True)
    risk_name: Mapped[str] = mapped_column(String(120), default="")
    risk_level: Mapped[str] = mapped_column(String(10), default="MEDIUM")
    clause_number: Mapped[str] = mapped_column(String(50), default="")
    library_id: Mapped[int | None] = mapped_column(
        ForeignKey("risk_suggestions.id", ondelete="SET NULL")
    )
    matched_library_ids: Mapped[list] = mapped_column(JSON, default=list)
    enterprise_text: Mapped[str] = mapped_column(Text, default="")
    standard_clause_id: Mapped[int | None] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="SET NULL")
    )
    standard_text: Mapped[str] = mapped_column(Text, default="")
    ai_text: Mapped[str] = mapped_column(Text, default="")
    final_text: Mapped[str] = mapped_column(Text, default="")
    alternatives: Mapped[list] = mapped_column(JSON, default=list)
    #: ENTERPRISE (matched policy) | AI_ONLY (no enterprise match)
    source: Mapped[str] = mapped_column(String(20), default="AI_ONLY")
    #: PROPOSED | ADOPTED | EDITED | ALTERNATIVE | REJECTED | PUBLISHED
    status: Mapped[str] = mapped_column(String(20), default="PROPOSED", index=True)
    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    reviewer_note: Mapped[str] = mapped_column(Text, default="")
    reject_reason: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    generated_by: Mapped[str] = mapped_column(String(30), default="mock")


class ContractBusinessResponse(Entity):
    """Requester's answer to a legal revision (coordination with the counterparty)."""

    __tablename__ = "contract_business_responses"
    contract_id: Mapped[int] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    review_id: Mapped[int | None] = mapped_column(
        ForeignKey("contract_reviews.id", ondelete="SET NULL")
    )
    contract_version: Mapped[int] = mapped_column(Integer, default=1, index=True)
    responded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    decision: Mapped[str] = mapped_column(String(20), index=True)
    comment: Mapped[str] = mapped_column(Text, default="")


class Notification(Entity):
    """In-app notification delivered to one user (bell menu)."""

    __tablename__ = "notifications"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    type: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    contract_id: Mapped[int | None] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)


class AuditLog(Entity):
    """Administrative / business action trail (no contract text is stored)."""

    __tablename__ = "audit_logs"
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    actor_name: Mapped[str] = mapped_column(String(80), default="")
    actor_role: Mapped[str] = mapped_column(String(20), default="")
    action: Mapped[str] = mapped_column(String(60), index=True)
    target_type: Mapped[str] = mapped_column(String(40), default="")
    target_id: Mapped[int | None] = mapped_column(Integer, index=True)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str] = mapped_column(String(64), default="")


class ContractPage(Versioned):
    __tablename__ = "contract_pages"
    page_number: Mapped[int] = mapped_column(Integer)
    width: Mapped[float] = mapped_column(Float, default=0)
    height: Mapped[float] = mapped_column(Float, default=0)
    image_path: Mapped[str | None] = mapped_column(String(255))
    raw_ocr_text: Mapped[str] = mapped_column(Text, default="")
    normalized_text: Mapped[str] = mapped_column(Text, default="")
    blocks: Mapped[list] = mapped_column(JSON, default=list)
    extraction_method: Mapped[str] = mapped_column(String(30))
    warning: Mapped[str | None] = mapped_column(Text)


class ContractClause(Versioned):
    __tablename__ = "contract_clauses"
    clause_number: Mapped[str] = mapped_column(String(50))
    clause_title: Mapped[str] = mapped_column(String(255))
    clause_text: Mapped[str] = mapped_column(Text)
    page_start: Mapped[int] = mapped_column(Integer)
    page_end: Mapped[int] = mapped_column(Integer)
    position_start: Mapped[int] = mapped_column(Integer)
    position_end: Mapped[int] = mapped_column(Integer)
    bbox: Mapped[list | None] = mapped_column(JSON)


class ContractElement(Versioned):
    __tablename__ = "contract_elements"
    key: Mapped[str] = mapped_column(String(60))
    label: Mapped[str] = mapped_column(String(80))
    value: Mapped[str | None] = mapped_column(Text)
    normalized_value: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0)
    source_text: Mapped[str] = mapped_column(Text, default="")
    page_number: Mapped[int | None] = mapped_column(Integer)
    bbox: Mapped[list | None] = mapped_column(JSON)


class ReviewTask(Versioned):
    __tablename__ = "review_tasks"
    status: Mapped[str] = mapped_column(String(20), default="PENDING", index=True)
    stage: Mapped[str] = mapped_column(String(40), default="UPLOAD")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage_description: Mapped[str] = mapped_column(String(255), default="等待审核")
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(30), default="v1")
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    result_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)


class RiskRule(Entity):
    __tablename__ = "risk_rules"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(60), index=True)
    description: Mapped[str] = mapped_column(Text)
    default_level: Mapped[str] = mapped_column(String(10))
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    regex_pattern: Mapped[str] = mapped_column(String(1000), default="")
    condition_description: Mapped[str] = mapped_column(Text, default="")
    suggestion_template: Mapped[str] = mapped_column(Text)
    applicable_contract_types: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class RiskFinding(Versioned):
    __tablename__ = "risk_findings"
    risk_type: Mapped[str] = mapped_column(String(80), index=True)
    risk_name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60))
    risk_level: Mapped[str] = mapped_column(String(10), index=True)
    original_clause: Mapped[str] = mapped_column(Text)
    evidence: Mapped[str] = mapped_column(Text)
    page_number: Mapped[int | None] = mapped_column(Integer)
    bbox: Mapped[list | None] = mapped_column(JSON)
    clause_number: Mapped[str] = mapped_column(String(50), default="")
    reason: Mapped[str] = mapped_column(Text)
    potential_impact: Mapped[str] = mapped_column(Text)
    matched_rule: Mapped[str | None] = mapped_column(String(80))
    suggestion: Mapped[str] = mapped_column(Text)
    suggested_clause: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(30), default="v1")
    llm_call_id: Mapped[int | None] = mapped_column(ForeignKey("llm_call_logs.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StandardClause(Entity):
    __tablename__ = "standard_clauses"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    contract_type: Mapped[str] = mapped_column(String(40), default="ALL", index=True)
    clause_category: Mapped[str] = mapped_column(String(60), index=True)
    standard_text: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, default="")
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    risk_level_if_missing: Mapped[str] = mapped_column(String(10), default="MEDIUM")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class ClauseComparison(Versioned):
    __tablename__ = "clause_comparisons"
    standard_clause_id: Mapped[int | None] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="SET NULL")
    )
    standard_name: Mapped[str] = mapped_column(String(100))
    standard_clause: Mapped[str] = mapped_column(Text)
    actual_clause: Mapped[str] = mapped_column(Text)
    clause_number: Mapped[str] = mapped_column(String(50), default="")
    similarity_score: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20))
    difference: Mapped[str] = mapped_column(Text)
    risk_level: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str] = mapped_column(Text)


class MissingClause(Versioned):
    __tablename__ = "missing_clauses"
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(60))
    risk_level: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(Text)
    recommended_clause: Mapped[str] = mapped_column(Text)


class VisualFinding(Versioned):
    __tablename__ = "visual_findings"
    page_number: Mapped[int] = mapped_column(Integer)
    finding_type: Mapped[str] = mapped_column(String(20))
    bbox: Mapped[list | None] = mapped_column(JSON)
    confidence: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20))
    evidence_image: Mapped[str | None] = mapped_column(String(255))
    related_party: Mapped[str | None] = mapped_column(String(255))
    reason: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20))
    party_match: Mapped[str] = mapped_column(String(30), default="UNVERIFIED")


class ChatSession(Entity):
    __tablename__ = "chat_sessions"
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(120), default="合同咨询")


class ChatMessage(Entity):
    __tablename__ = "chat_messages"
    session_id: Mapped[int] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    revision: Mapped[dict | None] = mapped_column(JSON)
    provider: Mapped[str | None] = mapped_column(String(30))
    model: Mapped[str | None] = mapped_column(String(120))
    review_version: Mapped[int] = mapped_column(Integer, default=0)


class Feedback(Entity):
    __tablename__ = "feedback"
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    risk_id: Mapped[int] = mapped_column(ForeignKey("risk_findings.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    is_correct: Mapped[bool] = mapped_column(Boolean)
    corrected_risk_level: Mapped[str | None] = mapped_column(String(10))
    corrected_risk_type: Mapped[str | None] = mapped_column(String(80))
    corrected_suggestion: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str] = mapped_column(Text, default="")
    __table_args__ = (UniqueConstraint("risk_id", "user_id"), {"mysql_charset": "utf8mb4"})


class PromptVersion(Entity):
    __tablename__ = "prompt_versions"
    prompt_name: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(30))
    content: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("prompt_name", "prompt_version"), {"mysql_charset": "utf8mb4"})


class LLMCallLog(Entity):
    __tablename__ = "llm_call_logs"
    contract_id: Mapped[int | None] = mapped_column(
        ForeignKey("contracts.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[int | None] = mapped_column(ForeignKey("review_tasks.id", ondelete="SET NULL"))
    prompt_version_id: Mapped[int | None] = mapped_column(ForeignKey("prompt_versions.id"))
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(120))
    prompt_name: Mapped[str] = mapped_column(String(80))
    prompt_version: Mapped[str] = mapped_column(String(30))
    duration: Mapped[float] = mapped_column(Float)
    token_usage: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20))
    error_code: Mapped[str | None] = mapped_column(String(60))
    input_hash: Mapped[str] = mapped_column(String(64))


class Evaluation(Entity):
    __tablename__ = "evaluations"
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    dataset_name: Mapped[str] = mapped_column(String(120))
    dataset_hash: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(30))
    sample_count: Mapped[int] = mapped_column(Integer)
    metrics: Mapped[dict] = mapped_column(JSON)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    feedback_ids: Mapped[list] = mapped_column(JSON, default=list)
    review_task_ids: Mapped[list] = mapped_column(JSON, default=list)


Index(
    "ix_page_version_number", ContractPage.contract_id, ContractPage.review_version, ContractPage.page_number
)
Index("ix_risk_version_level", RiskFinding.contract_id, RiskFinding.review_version, RiskFinding.risk_level)
