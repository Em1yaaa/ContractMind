from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Level = Literal["HIGH", "MEDIUM", "LOW"]
ContractKind = Literal[
    "PURCHASE",
    "SALES",
    "NDA",
    "OUTSOURCING",
    "EMPLOYMENT",
    "LEASE",
    "TECH_SERVICE",
    "SOFTWARE",
    "COOPERATION",
    "LOAN",
    "OTHER",
]


class Classification(BaseModel):
    contract_type: ContractKind
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(max_length=180)
    evidence: str = Field(max_length=120)


class ElementItem(BaseModel):
    key: str
    value: str | None = None
    normalized_value: str | None = None
    confidence: float = Field(default=0, ge=0, le=1)
    source_text: str = ""


class ElementResult(BaseModel):
    elements: list[ElementItem] = Field(default_factory=list, max_length=30)


class RiskItem(BaseModel):
    risk_type: str = Field(max_length=80)
    risk_name: str = Field(max_length=120)
    category: str = Field(default="其他", max_length=60)
    risk_level: Level
    original_clause: str = ""
    evidence: str = Field(min_length=1, max_length=600)
    page_number: int | None = None
    bbox: list[float] | None = None
    clause_number: str = ""
    reason: str = Field(max_length=500)
    potential_impact: str = Field(max_length=400)
    matched_rule: str | None = None
    suggestion: str = Field(max_length=500)
    suggested_clause: str = Field(max_length=1200)
    confidence: float = Field(ge=0, le=1)
    source: Literal["RULE", "LLM", "HYBRID", "VISUAL"] = "LLM"


class RiskResult(BaseModel):
    risks: list[RiskItem] = Field(default_factory=list, max_length=30)


class ComparisonResult(BaseModel):
    status: Literal["MATCH", "PARTIAL_MATCH", "DEVIATION", "MISSING"]
    difference: str = Field(max_length=400)
    reason: str = Field(max_length=300)
    risk_level: Level
    suggestion: str = Field(max_length=800)


class ReviewSummary(BaseModel):
    overall_assessment: str = Field(max_length=600)
    top_issues: list[str] = Field(max_length=5)
    priority_actions: list[str] = Field(max_length=5)
    signing_recommendation: Literal["RECOMMENDED", "RECOMMENDED_AFTER_REVISION", "NOT_RECOMMENDED"]


class Revision(BaseModel):
    original_clause: str = Field(min_length=1, max_length=24000)
    suggested_clause: str = Field(min_length=1, max_length=12000)
    changes: list[str] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=1, max_length=2000)
    risk_reduction: str = Field(min_length=1, max_length=1000)


class ChatAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=8000)
    citations: list[str] = Field(default_factory=list, max_length=12)
    revision: Revision | None = None


class VisualResult(BaseModel):
    page_number: int = Field(ge=1)
    finding_type: Literal["SEAL", "SIGNATURE"]
    bbox: list[float] | None = None
    confidence: float = Field(ge=0, le=1)
    status: Literal["DETECTED", "MISSING", "UNCERTAIN"]
    evidence_image: str | None = None
    related_party: str | None = None
    reason: str
    source: Literal["CV", "VLM", "HYBRID"]
    party_match: Literal["MATCH", "POSSIBLE_MATCH", "MISMATCH", "UNVERIFIED"] = "UNVERIFIED"

    @field_validator("bbox")
    @classmethod
    def valid_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is not None and (
            len(value) != 4 or min(value) < 0 or value[2] <= value[0] or value[3] <= value[1]
        ):
            raise ValueError("bbox must contain ordered x1,y1,x2,y2 coordinates")
        return value


class VisualConfirmation(BaseModel):
    status: Literal["DETECTED", "MISSING", "UNCERTAIN"]
    confidence: float = Field(ge=0, le=1)
    reason: str


class RuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_\-]+$")
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=60)
    description: str = Field(max_length=5000)
    default_level: Level = "MEDIUM"
    keywords: list[str] = Field(default_factory=list, max_length=50)
    regex_pattern: str = Field(default="", max_length=1000)
    condition_description: str = ""
    suggestion_template: str = Field(min_length=1, max_length=5000)
    applicable_contract_types: list[str] = Field(default_factory=list)
    enabled: bool = True

    @field_validator("regex_pattern")
    @classmethod
    def validate_pattern(cls, value: str) -> str:
        import regex

        try:
            regex.compile(value)
        except regex.error as exc:
            raise ValueError("无效正则表达式") from exc
        return value


class StandardInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_\-]+$")
    name: str = Field(min_length=1, max_length=100)
    contract_type: str = Field(default="ALL", max_length=40)
    clause_category: str = Field(min_length=1, max_length=60)
    standard_text: str = Field(min_length=5, max_length=12000)
    description: str = Field(default="", max_length=5000)
    keywords: list[str] = Field(default_factory=list, max_length=50)
    required: bool = True
    risk_level_if_missing: Level = "MEDIUM"
    enabled: bool = True


class FeedbackInput(BaseModel):
    is_correct: bool
    corrected_risk_level: Level | None = None
    corrected_risk_type: str | None = Field(default=None, max_length=80)
    corrected_suggestion: str | None = Field(default=None, max_length=5000)
    comment: str = Field(default="", max_length=2000)


class MessageInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    review_version: int | None = Field(default=None, ge=1)
    content: str = Field(min_length=1, max_length=4000)
