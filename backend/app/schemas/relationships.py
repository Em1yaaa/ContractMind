"""Source-bearing enterprise records; imports are not registry verification."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class SourceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_title: str = Field(min_length=2, max_length=160)
    source_url: HttpUrl
    as_of: date
    source_kind: Literal["imported", "qcc"] = "imported"
    source_tool: str = Field(default="", max_length=80)

    @field_validator("as_of")
    @classmethod
    def not_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("资料日期不得晚于当前日期")
        return value


class CompanyRecord(SourceRecord):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    name: str = Field(min_length=2, max_length=160)
    entity_type: Literal["ORGANIZATION", "PERSON", "UNKNOWN"] = "ORGANIZATION"
    credit_code: str = Field(default="", pattern=r"^(?:[0-9A-HJ-NPQRTUWXY]{18})?$")
    registration_status: str = Field(default="", max_length=100)
    legal_representative: str = Field(default="", max_length=80)
    registered_address: str = Field(default="", max_length=300)
    registered_capital: str = Field(default="", max_length=100)
    established_on: str = Field(default="", max_length=50)


class CompanyRelation(SourceRecord):
    source_id: str = Field(max_length=64)
    target_id: str = Field(max_length=64)
    kind: Literal["PARENT_OF", "HOLDS", "CONTROLS", "GUARANTEES", "BRANCH_OF"]
    holding_percent: float | None = Field(default=None, ge=0, le=100)
    proportion_text: str = Field(default="", max_length=80)
    control_basis: str = Field(default="", max_length=250)


class CompanyDossier(BaseModel):
    model_config = ConfigDict(extra="forbid")
    companies: list[CompanyRecord] = Field(default_factory=list, max_length=100)
    relationships: list[CompanyRelation] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def valid_references(self):
        ids = [c.id for c in self.companies]
        if len(ids) != len(set(ids)):
            raise ValueError("企业 ID 不得重复")
        keys = set()
        for relation in self.relationships:
            key = (relation.source_id, relation.target_id, relation.kind)
            if (
                relation.source_id not in ids
                or relation.target_id not in ids
                or relation.source_id == relation.target_id
                or key in keys
            ):
                raise ValueError("关系端点无效、自环或关系重复")
            keys.add(key)
        return self


class EnterpriseLookup(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    party_id: str = Field(min_length=1, max_length=80)
    company_name: str = Field(min_length=4, max_length=160)
    credit_code: str = Field(default="", pattern=r"^(?:[0-9A-HJ-NPQRTUWXY]{18})?$")
    consent: Literal[True]
    include_relations: bool = False
    verify_risk: bool = False
