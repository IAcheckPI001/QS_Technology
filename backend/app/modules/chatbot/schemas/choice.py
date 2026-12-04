"""Lựa chọn có cấu trúc khi bot hỏi lại: event SSE `choice` và trường gửi lên `message.choice_ref`.

Sau cờ `CHAT_CHOICE_EVENTS_ENABLED` (mặc định tắt). Thiết kế:
docs/ai/reports/chat_choice_event_design_2026-12-04.md.
"""

from typing import Literal
from uuid import UUID

from pydantic import Field

from .default import InboundModel, OutboundModel

MAX_CHOICE_KEY_CHARS = 128
MAX_CHOICE_LABEL_CHARS = 120
MAX_CHOICE_OUT_OPTIONS = 6

ChoiceKind = Literal["model", "person"]
ChoiceSource = Literal["crm_agent", "website_qa"]
# Trạng thái của `choice_ref` trong lượt (thuộc tính trace, chỉ metadata).
ChoiceRefStatus = Literal["absent", "disabled", "accepted", "stale", "unknown_key"]


class ChoiceRef(InboundModel):
    """Client báo người dùng đã bấm phương án nào; server kiểm lại với lựa chọn đang chờ."""

    choice_id: UUID                        # = history_id của lượt đã hỏi (event `done`)
    key: str = Field(min_length=1, max_length=MAX_CHOICE_KEY_CHARS)


class ChoiceOptionOut(OutboundModel):
    n: int = Field(ge=1)
    label: str = Field(min_length=1, max_length=MAX_CHOICE_LABEL_CHARS)
    key: str = Field(min_length=1, max_length=MAX_CHOICE_KEY_CHARS)


class ChoiceOut(OutboundModel):
    """Payload của event SSE `choice` và trường `choice` của GET /history."""

    choice_id: UUID
    kind: ChoiceKind
    source: ChoiceSource
    question_type: Literal["confirm", "choose"]
    options: list[ChoiceOptionOut] = Field(min_length=1, max_length=MAX_CHOICE_OUT_OPTIONS)
    allow_free_text: bool = True
