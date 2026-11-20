from typing import Literal

from pydantic import BaseModel, Field

Action = Literal[
    "REPLACE",
    "DELETE",
    "ADD",
    "LIMIT",
    "CLARIFY",
    "NEGOTIATE",
]
PartyRole = Literal["ANY", "BUYER", "SUPPLIER", "LESSOR", "LESSEE", "EMPLOYER", "EMPLOYEE"]


class SuggestionItem(BaseModel):
    """One context-adjusted suggestion returned by the model."""

    risk_type: str = Field(max_length=80)
    clause_number: str = Field("", max_length=50)
    suggestion_text: str = Field(min_length=1, max_length=4000)
    rationale: str = Field("", max_length=2000)
    reference: str = Field("", max_length=200)
    used_library_ids: list[int] = Field(default_factory=list, max_length=20)
    confidence: float = Field(0.0, ge=0, le=1)


class SuggestionBatch(BaseModel):
    suggestions: list[SuggestionItem] = Field(default_factory=list, max_length=40)


class RiskSuggestionInput(BaseModel):
    risk_type: str = Field(min_length=1, max_length=80)
    applicable_contract_types: list[str] = Field(default_factory=list, max_length=20)
    party_role: PartyRole = "ANY"
    condition_text: str = Field("", max_length=2000)
    name: str = Field(min_length=1, max_length=120)
    description: str = Field("", max_length=4000)
    recommended_action: Action = "REPLACE"
    template_text: str = Field(min_length=1, max_length=6000)
    alternatives: list[dict] = Field(default_factory=list, max_length=10)
    is_mandatory: bool = False
    standard_clause_id: int | None = None
    priority: int = Field(50, ge=0, le=999)
    enabled: bool = True


class SuggestionAdopt(BaseModel):
    final_text: str | None = Field(None, max_length=6000)
    alternative_index: int | None = Field(None, ge=0, le=9)
    note: str = Field("", max_length=2000)


class SuggestionEdit(BaseModel):
    final_text: str = Field(min_length=1, max_length=6000)
    note: str = Field("", max_length=2000)


class SuggestionReject(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
