from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

CONTRACT_TYPE_CODES = {
    "PURCHASE", "SALES", "NDA", "OUTSOURCING", "EMPLOYMENT",
    "LEASE", "LOAN", "CONSTRUCTION", "LICENSE", "AGENCY", "OTHER",
}
RISK_TYPE_CODES = {
    "UNLIMITED_LIABILITY", "EXCESSIVE_LIQUIDATED_DAMAGES",
    "UNILATERAL_TERMINATION", "UNFAVORABLE_JURISDICTION",
    "UNREASONABLE_PAYMENT_TERMS", "AUTOMATIC_RENEWAL",
    "UNFAVORABLE_IP_OWNERSHIP", "OVERBROAD_CONFIDENTIALITY",
    "DATA_SECURITY_MISSING", "ACCEPTANCE_CRITERIA_UNCLEAR",
    "FORCE_MAJEURE_MISSING", "DISPUTE_RESOLUTION_MISSING",
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class LocatedEvidence(StrictModel):
    paragraphId: Annotated[str, Field(min_length=1, max_length=64)]
    pageNumber: Annotated[int | None, Field(ge=1)] = None
    excerpt: Annotated[str, Field(min_length=1, max_length=500)]


class ParagraphInput(StrictModel):
    paragraphId: Annotated[str, Field(min_length=1, max_length=64)]
    paragraphIndex: Annotated[int, Field(ge=0)]
    pageNumber: Annotated[int | None, Field(ge=1)] = None
    text: Annotated[str, Field(min_length=1, max_length=10000)]
    boundingBox: str | None = None


class ModelInvocationMetadata(StrictModel):
    modelName: str
    modelVersion: str
    promptVersion: str
    latencyMs: Annotated[int, Field(ge=0)]
    inputTokenCount: Annotated[int, Field(ge=0)]
    outputTokenCount: Annotated[int, Field(ge=0)]
    requestId: str


class ClassificationRequest(StrictModel):
    contractId: Annotated[int, Field(gt=0)]
    title: Annotated[str, Field(max_length=500)] = ""
    paragraphs: Annotated[list[ParagraphInput], Field(min_length=1, max_length=2000)]
    allowedTypes: Annotated[list[str], Field(min_length=5, max_length=11)]

    @field_validator("allowedTypes")
    @classmethod
    def validate_types(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value) or not set(value).issubset(CONTRACT_TYPE_CODES):
            raise ValueError("allowedTypes contains duplicate or unknown code")
        return value


class ClassificationResult(StrictModel):
    typeCode: str
    typeName: Annotated[str, Field(min_length=1, max_length=64)]
    confidence: Annotated[float, Field(ge=0, le=1)]
    reasoningSummary: Annotated[str, Field(min_length=1, max_length=1000)]
    evidence: Annotated[list[LocatedEvidence], Field(min_length=1, max_length=20)]

    @field_validator("typeCode")
    @classmethod
    def validate_type(cls, value: str) -> str:
        if value not in CONTRACT_TYPE_CODES:
            raise ValueError("unknown contract type")
        return value


class PartyValue(StrictModel):
    name: str
    role: str
    normalizedName: str


class ExtractedField(StrictModel):
    fieldCode: Literal["PARTY_A", "PARTY_B", "SIGNING_DATE", "CONTRACT_AMOUNT", "PERFORMANCE_TERM", "DISPUTE_RESOLUTION"]
    fieldName: str
    rawValue: str
    normalizedValue: str
    confidence: Annotated[float, Field(ge=0, le=1)]
    evidence: Annotated[list[LocatedEvidence], Field(max_length=10)]


class ExtractionRequest(StrictModel):
    contractId: Annotated[int, Field(gt=0)]
    contractType: str
    paragraphs: Annotated[list[ParagraphInput], Field(min_length=1, max_length=2000)]


class ExtractionResult(StrictModel):
    fields: Annotated[list[ExtractedField], Field(min_length=5, max_length=10)]


class RiskItem(StrictModel):
    riskType: str
    riskName: str
    riskLevel: Literal["HIGH", "MEDIUM", "LOW"]
    sourceText: str
    paragraphId: str | None = None
    pageNumber: Annotated[int | None, Field(ge=1)] = None
    reason: str
    legalOrBusinessBasis: str
    modificationSuggestion: str
    suggestedClause: str
    confidence: Annotated[float, Field(ge=0, le=1)]

    @field_validator("riskType")
    @classmethod
    def validate_risk(cls, value: str) -> str:
        if value not in RISK_TYPE_CODES:
            raise ValueError("unknown risk type")
        return value


class ClauseCandidate(StrictModel):
    clauseId: Annotated[int, Field(gt=0)]
    clauseType: str
    riskType: str | None = None
    title: str
    content: str


class RiskAuditRequest(StrictModel):
    contractId: Annotated[int, Field(gt=0)]
    contractType: str
    paragraphs: Annotated[list[ParagraphInput], Field(min_length=1, max_length=2000)]
    standardClauses: Annotated[list[ClauseCandidate], Field(max_length=200)]


class ClauseComparison(StrictModel):
    standardClauseId: Annotated[int, Field(gt=0)]
    comparisonStatus: Literal["MATCHED", "DEVIATED", "MISSING"]
    comparedParagraphIds: list[str]
    deviationSummary: str
    completionSuggestion: str
    confidence: Annotated[float, Field(ge=0, le=1)]


class RiskAuditResult(StrictModel):
    risks: Annotated[list[RiskItem], Field(max_length=100)]
    clauseComparisons: Annotated[list[ClauseComparison], Field(max_length=200)]
    auditSummary: Annotated[str, Field(min_length=1, max_length=3000)]


class GraphNode(StrictModel):
    nodeCode: str
    nodeType: Literal["CONTRACT", "PARTY", "CLAUSE", "AMOUNT", "DATE", "TERM", "OBLIGATION", "RIGHT", "JURISDICTION", "RISK"]
    nodeName: str
    normalizedValue: str
    paragraphId: str | None = None
    pageNumber: Annotated[int | None, Field(ge=1)] = None
    confidence: Annotated[float, Field(ge=0, le=1)]


class GraphEdge(StrictModel):
    sourceNodeCode: str
    targetNodeCode: str
    relationType: Literal["PARTY_TO_CONTRACT", "PARTY_HAS_RIGHT", "PARTY_HAS_OBLIGATION", "CLAUSE_CONTAINS_AMOUNT", "CLAUSE_CONTAINS_DATE", "CLAUSE_REFERENCES", "CLAUSE_CONFLICTS_WITH", "RISK_LOCATED_IN", "POSSIBLE_ENTITY_CONFLICT"]
    relationName: str
    reason: str
    paragraphId: str | None = None
    confidence: Annotated[float, Field(ge=0, le=1)]


class GraphExtractionRequest(StrictModel):
    contractId: Annotated[int, Field(gt=0)]
    paragraphs: Annotated[list[ParagraphInput], Field(min_length=1, max_length=2000)]
    extractedFields: list[dict]
    risks: list[dict]


class GraphExtractionResult(StrictModel):
    nodes: Annotated[list[GraphNode], Field(max_length=1000)]
    edges: Annotated[list[GraphEdge], Field(max_length=2000)]


class ChatTurn(StrictModel):
    role: Literal["USER", "ASSISTANT"]
    content: Annotated[str, Field(min_length=1, max_length=5000)]


class ChatAdviceRequest(StrictModel):
    contractId: Annotated[int, Field(gt=0)]
    question: Annotated[str, Field(min_length=1, max_length=2000)]
    history: Annotated[list[ChatTurn], Field(max_length=20)]
    paragraphs: Annotated[list[ParagraphInput], Field(min_length=1, max_length=2000)]
    risks: list[dict]


class ClauseRevision(StrictModel):
    affectedClause: str
    beforeText: str
    suggestedText: str
    reason: str
    relatedImpact: str
    paragraphId: str
    pageNumber: Annotated[int | None, Field(ge=1)] = None
    riskWarning: str


class ChatAdviceResult(StrictModel):
    answerSummary: str
    revisions: Annotated[list[ClauseRevision], Field(min_length=1, max_length=20)]


R = TypeVar("R", bound=BaseModel)


class LlmResponse(StrictModel, Generic[R]):
    result: R
    metadata: ModelInvocationMetadata
