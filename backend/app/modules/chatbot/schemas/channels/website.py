"""Hợp đồng public của POST /chat/website."""

from typing import Any, Literal
from uuid import UUID

from pydantic import ValidationError, ValidatorFunctionWrapHandler, field_validator

from ..choice import ChoiceRef
from ..default import SCHEMA_VERSION, ClientContext, InboundModel, MessageText


class ChatMessageIn(InboundModel):
    # message_id do server sinh; client chống gửi trùng bằng header Idempotency-Key.
    # text luôn bắt buộc: khi bấm nút, client gửi đúng nhãn đã bấm (lịch sử, client không hiểu choice_ref).
    text: MessageText
    # Người dùng bấm nút của event `choice`; server kiểm lại, sai thì xử lý như tin nhắn văn bản.
    choice_ref: ChoiceRef | None = None

    @field_validator("choice_ref", mode="wrap")
    @classmethod
    def _drop_malformed_choice_ref(cls, value: Any, handler: ValidatorFunctionWrapHandler) -> ChoiceRef | None:
        # Trường tùy chọn: sai dạng thì bỏ (không 422), tin nhắn vẫn đi theo đường văn bản.
        try:
            return handler(value)
        except ValidationError:
            return None


class WebsiteChatIn(InboundModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    session_id: UUID | None = None
    message: ChatMessageIn
    client_context: ClientContext | None = None
