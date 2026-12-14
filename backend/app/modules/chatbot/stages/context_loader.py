
import logging
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError

from app.db.models.history import ChatHistory
from app.modules.chatbot.extraction.validate_registry import resolve_models
from app.modules.chatbot.schemas.system import (
    Conversation,
    ConversationMessage,
    ConversationState,
    PendingClarification,
    RetrievalScope,
    QueryInfo,
    RunContext,
    RunState
)
from app.modules.chatbot.schemas.inbound import Branch, ChannelType, InboundRequest
# Re-export: router và test đang import các lỗi này từ context_loader.
from app.modules.chatbot.stages.errors import ContextBudgetError, ContextConfigurationError

__all__ = ["ContextBudgetError", "ContextConfigurationError", "ContextLoader", "load_conversation_state"]

log = logging.getLogger(__name__)


class ContextHistory(Protocol):
    async def list_for_context(self, *, session_id: UUID, limit: int | None = None) -> list[ChatHistory]: ...


class ContextLoader:
    name = "context_loader"

    def __init__(self, history_repository: ContextHistory, history_turns: int | None = None) -> None:
        """history_turns: chỉ đọc chừng này lượt hoàn tất gần nhất (CONTEXT_HISTORY_TURNS); None = cả phiên."""
        self._history_repository = history_repository
        self._history_turns = history_turns

    @staticmethod
    def resolve_retrieval_scope(request: InboundRequest) -> RetrievalScope:
        # Website, hoặc CRM chưa có branch (branch chưa dùng): tra cả hai collection.
        if request.channel.type is ChannelType.WEBSITE or request.channel.branch is None:
            return RetrievalScope(collections=[
                "crm-technical",
                "crm-sale",
            ])
        collection = (
            "crm-technical"
            if request.channel.branch is Branch.SUPPORT_TECHNICAL
            else "crm-sale"
        )
        return RetrievalScope(collections=[collection])

    async def execute(self, state: RunState) -> RunContext:
        request = state.input
        limit = {"limit": self._history_turns} if self._history_turns else {}
        histories = await self._history_repository.list_for_context(
            session_id=UUID(request.session.session_id), **limit,
        )
        messages: list[ConversationMessage] = []
        for history in histories:
            base_id = str(history.id)
            messages.append(ConversationMessage(
                role="user",
                content=history.query_origin,
                message_id=f"{base_id}:user",
            ))
            if history.answer:
                messages.append(ConversationMessage(
                    role="assistant",
                    content=history.answer,
                    message_id=f"{base_id}:assistant",
                ))
        context = RunContext(
            conversation=Conversation(
                summary=None,
                state=self._load_state(histories, request.session.session_id),
                history=messages,
            ),
            query=QueryInfo(origin=request.message.text),
            retrieval_scope=self.resolve_retrieval_scope(request),
        )
        state.context_input = context
        state.context_status = "loaded"
        return context

    @staticmethod
    def _load_state(histories: list, session_id: str) -> ConversationState:
        """State is carried by the latest completed turn; invalid fields are dropped one by one."""
        raw = getattr(histories[-1], "conversation_state", None) if histories else None
        state, dropped = load_conversation_state(raw)
        if dropped:
            # Chỉ log tên field, không log giá trị (có thể chứa nội dung hội thoại).
            log.warning(
                "conversation_state partially invalid session_id=%s dropped_fields=%s",
                session_id,
                ",".join(dropped),
            )
        return state


def load_conversation_state(raw: object) -> tuple[ConversationState, list[str]]:
    """Đọc state đã lưu mà không reset toàn bộ khi schema đổi.

    1. Bỏ field không còn trong schema (chỉ khi đọc; khi ghi model vẫn extra="forbid").
    2. Nếu vẫn lỗi: gán từng field lên state mặc định (validate_assignment), giữ field
       hợp lệ như mode/ticket_id, bỏ field lỗi (vd. pending hỏng thì bỏ pending).
    Trả về state và tên các field bị bỏ.
    """
    if not raw:
        return ConversationState(), []
    if not isinstance(raw, dict):
        return ConversationState(), ["<root>"]

    fields = ConversationState.model_fields
    dropped = [key for key in raw if key not in fields]
    data = {key: value for key, value in raw.items() if key in fields}
    pending = data.get("pending")
    if isinstance(pending, dict):
        pending_fields = PendingClarification.model_fields
        dropped += [f"pending.{key}" for key in pending if key not in pending_fields]
        data["pending"] = {key: value for key, value in pending.items() if key in pending_fields}

    try:
        state = ConversationState.model_validate(data)
    except ValidationError:
        state = ConversationState()
        for key, value in data.items():
            try:
                setattr(state, key, value)
            except ValidationError:
                dropped.append(key)
    # Giữ thứ tự cũ → mới, kể cả khi mã lưu trước đây (10i) và mã hiện tại
    # (10iV) cùng trỏ tới một model. Pending giữ thứ tự lựa chọn đã gửi cho khách.
    models = [(resolve_models([model])[0] or [model])[0] for model in state.last_models]
    state.last_models = list(dict.fromkeys(reversed(models)))[::-1]
    if state.active_model:
        canonical, _, _ = resolve_models([state.active_model])
        if canonical:
            state.active_model = canonical[0]
    return state, dropped

