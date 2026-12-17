from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.chatbot.schemas.default import Identifier


class Feedback(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    session_id: UUID
    history_id: UUID
    user_id: Identifier
    action: Literal["ask", "edit", "confirm"]
    proposed: str | None = Field(default=None, min_length=1, max_length=8000)

    @model_validator(mode="after")
    def check_edit(self):
        if (self.action == "edit") != (self.proposed is not None):
            raise ValueError("Chỉ thao tác Sửa cần nội dung đề xuất")
        return self


class DecisionFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["approve", "reject"]
    correction: str | None = Field(default=None, min_length=1, max_length=8000)
    # `current_version` của tin chuyên gia đã xem (0 khi chưa có bản), để quyết định cũ gửi lại sau khi
    # yêu cầu được gửi lần mới không ghi đè bản mới.
    version: int = Field(ge=0)

    @model_validator(mode="after")
    def check_correction(self):
        if self.decision == "reject" and self.correction is not None:
            raise ValueError("Không sửa nội dung khi từ chối")
        return self


class ReviewDecision(DecisionFields):
    reviewer_id: Identifier


class WidgetIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: Identifier


class WidgetDecision(DecisionFields):
    user_id: Identifier


class ReviewAccess(BaseModel):
    role: Literal["staff", "expert"]
    drafts: Literal[True] | None = None


ReviewReason = Literal["contradiction", "expert_owned", "source_changed", "ambiguous", "concurrent_update"]


class PendingReview(BaseModel):
    history_id: UUID
    sender_id: Identifier
    created_at: datetime
    question: str
    original: str
    proposed: str | None
    current_answer: str | None
    base_version: int
    reason: ReviewReason | None


class ReviewResult(BaseModel):
    history_id: UUID
    status: Literal["pending", "published", "rejected", "conflict"]
    answer: str | None = None
    version: int | None = None
    # Vì sao hệ thống chuyển chuyên gia (D-020); không có khi nhân viên chủ động Hỏi.
    reason: ReviewReason | None = None


class ReviewLookup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID
    user_id: Identifier
    history_ids: list[UUID] = Field(default_factory=list, max_length=100)


class ReviewUpdate(ReviewResult):
    approved_by: Literal["staff", "expert"] | None = None
    question: str | None = None
    original: str | None = None


class CrmReviewMessage(BaseModel):
    request_id: UUID
    user_id: str
    sender_id: str
    sender: Literal["nhân viên"] = "nhân viên"
    model: str
    question: str
    answer: str
    proposed: str | None
    created_at: datetime
    status: Literal["pending"] = "pending"
    # D-020: vì sao hệ thống chuyển chuyên gia (None khi nhân viên bấm Hỏi) và bản đang được dùng.
    reason: ReviewReason | None = None
    current_answer: str | None = None
    current_version: int = Field(ge=0)
