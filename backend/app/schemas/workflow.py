from typing import Literal

from pydantic import BaseModel, Field

Conclusion = Literal["PASS", "REVISE", "SUPPLEMENT", "REJECT"]
Decision = Literal["APPROVED", "RETURNED", "REJECTED", "ON_HOLD"]
Role = Literal["ADMIN", "BUSINESS", "REVIEWER", "APPROVER"]


class ReviewSubmit(BaseModel):
    conclusion: Conclusion
    opinion: str = Field(min_length=1, max_length=5000)
    internal_note: str = Field("", max_length=5000)


class ReviewStart(BaseModel):
    internal_note: str = Field("", max_length=5000)


class ApprovalInput(BaseModel):
    decision: Decision
    comment: str = Field("", max_length=5000)


class AttachmentNote(BaseModel):
    note: str = Field("", max_length=255)


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=200)
    display_name: str = Field(min_length=1, max_length=80)
    role: Role


class UserUpdate(BaseModel):
    display_name: str | None = Field(None, min_length=1, max_length=80)
    role: Role | None = None
    enabled: bool | None = None


class PasswordReset(BaseModel):
    # ``None`` lets the server generate a random password (never a fixed default).
    password: str | None = Field(None, min_length=8, max_length=200)
