from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .feedback import ReviewResult, WidgetIdentity


class DraftScope(WidgetIdentity):
    history_id: UUID
    session_id: UUID | None = None
    queue_version: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def one_scope(self):
        if (self.session_id is None) == (self.queue_version is None):
            raise ValueError("Expected session or queue version")
        return self


class Proof(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(gt=0, strict=True)
    digest: str = Field(pattern="^[0-9a-f]{64}$")


class DraftReference(Proof):
    draft_id: UUID


class DraftAction(DraftScope, Proof):
    pass


class ComposeDraft(DraftScope):
    confirmed_question: str | None = Field(default=None, max_length=2000)
    confirmed_version: int | None = Field(default=None, ge=1)
    mode: Literal["notes", "rewrite"] = "notes"
    content: str = Field(min_length=1, max_length=8000)
    previous: DraftReference | None = None

    @model_validator(mode="after")
    def check_text(self):
        if not self.content.strip() or "\x00" in self.content or (self.mode == "rewrite" and not self.previous):
            raise ValueError("Invalid draft content")
        return self


class EditorialOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: str = Field(max_length=8000)
    changes: str = Field(max_length=800)
    clarification: str = Field(max_length=500)


class DraftPreview(DraftReference, EditorialOutput):
    history_id: UUID
    base_version: int
    current_answer: str | None
    # Chỉ có khi CRM_REVIEW_DRAFT_RELAXED: bộ kiểm nghi nháp đổi phạm vi hoặc có ý chưa đối chiếu được.
    warnings: list[Literal["scope_changed", "unverified"]] = Field(default_factory=list)


class DraftCancelled(BaseModel):
    cancelled: Literal[True] = True


class Clarify(BaseModel):
    clarification: str


class DraftContext(BaseModel):
    question: str | None = None
    current_answer: str | None
    base_version: int


class DraftResult(ReviewResult):
    approved_by: Literal["staff", "expert"] | None = None
