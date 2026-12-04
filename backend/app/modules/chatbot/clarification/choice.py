"""Nút chọn khi bot hỏi lại (event SSE `choice`, `message.choice_ref`). Hàm thuần, dùng chung hai kênh.

- crm-agent: lựa chọn đang chờ là `facts.pending_choice` (LC-20, code ghi từ output tool).
- website-qa (và kênh CRM chạy pipeline): `ConversationState.pending` loại `confirm`/`choose`, ứng viên là mã model.

Thiết kế: docs/ai/reports/chat_choice_event_design_2026-12-04.md.
"""

import re
from dataclasses import dataclass

from app.modules.chatbot.extraction.validate_registry import display_name
from app.modules.chatbot.schemas.choice import (
    MAX_CHOICE_LABEL_CHARS,
    MAX_CHOICE_OUT_OPTIONS,
    ChoiceOptionOut,
    ChoiceOut,
    ChoiceRef,
    ChoiceRefStatus,
)
from app.modules.chatbot.schemas.system import ChoiceOption, ConversationState, PendingClarification
from app.modules.chatbot.schemas.system.facts import clip

_SPACES = re.compile(r"\s+")


@dataclass(frozen=True)
class ChoiceResolution:
    status: ChoiceRefStatus
    option: ChoiceOption | None = None


def website_options(pending: PendingClarification | None) -> list[ChoiceOption]:
    """Ứng viên của câu hỏi model thành phương án; `open` (không ứng viên) không có phương án."""
    if pending is None or pending.question_type not in ("confirm", "choose"):
        return []
    return [
        ChoiceOption(n=n, label=_model_label(code), key=code)
        for n, code in enumerate(pending.candidates[:MAX_CHOICE_OUT_OPTIONS], start=1)
    ]


def _model_label(code: str) -> str:
    """Tên hiển thị kèm mã khi tên không chứa mã: 6AH → "Astro 6AH", mã lạ → giữ nguyên."""
    name = display_name(code)
    return name if code.lower() in name.lower() else f"{name} ({code})"


def waiting_choice(
    conversation: ConversationState, *, agent: bool, owner: str | None,
) -> tuple[str | None, list[ChoiceOption]]:
    """(history_id của lượt đã hỏi, các phương án) của lựa chọn đang chờ; không có thì (None, [])."""
    if agent:
        facts = conversation.facts
        # Như runner: facts của nhân viên khác không dùng cho lượt này.
        if facts.owner not in (None, owner) or facts.pending_choice is None:
            return None, []
        return facts.pending_choice.asked_history_id, list(facts.pending_choice.options)
    pending = conversation.pending
    if pending is None:
        return None, []
    return pending.asked_history_id, website_options(pending)


def resolve_choice_ref(
    ref: ChoiceRef | None,
    *,
    enabled: bool,
    asked_history_id: str | None,
    options: list[ChoiceOption],
) -> ChoiceResolution:
    """Kiểm nút đã bấm với lựa chọn đang chờ. Không khớp thì lượt đi theo đường văn bản (không lỗi)."""
    if ref is None:
        return ChoiceResolution("absent")
    if not enabled:
        return ChoiceResolution("disabled")
    if not options or asked_history_id is None or str(ref.choice_id) != asked_history_id:
        return ChoiceResolution("stale")
    option = next((item for item in options if item.key == ref.key), None)
    if option is None:
        return ChoiceResolution("unknown_key")
    return ChoiceResolution("accepted", option)


def _normalize(text: str) -> str:
    return _SPACES.sub(" ", text.lower()).strip()


def choice_matches_answer(options: list[ChoiceOption], answer: str) -> bool:
    """Câu trả lời của LLM có thật sự hỏi các phương án này: chứa nhãn hoặc khóa của ít nhất 2 phương án
    (1 khi chỉ có 1). Chống gửi nút khi LLM đã tự chọn hoặc liệt kê khác danh sách code dựng."""
    text = _normalize(answer)
    hits = sum(
        1 for item in options
        if (item.label and _normalize(item.label) in text) or _normalize(item.key) in text
    )
    return hits >= min(2, len(options))


def _choice_out(
    history_id: str, kind: str, source: str, question_type: str, options: list[ChoiceOption],
) -> ChoiceOut:
    return ChoiceOut(
        choice_id=history_id,
        kind=kind,
        source=source,
        question_type=question_type,
        options=[
            ChoiceOptionOut(n=item.n, label=clip(item.label or item.key, MAX_CHOICE_LABEL_CHARS), key=item.key)
            for item in options[:MAX_CHOICE_OUT_OPTIONS]
        ],
    )


def turn_choice_out(
    next_state: ConversationState, *, agent: bool, history_id: str, answer: str,
) -> tuple[ChoiceOut | None, bool]:
    """Event `choice` của lượt vừa xong và cờ `suppressed` (có lựa chọn mới nhưng câu trả lời không khớp).

    Chỉ lựa chọn do chính lượt này hỏi (asked_history_id = history_id); lựa chọn còn sống từ lượt trước
    (pending website giữ qua TTL) không gửi lại.
    """
    if agent:
        choice = next_state.facts.pending_choice
        if choice is None or choice.asked_history_id != history_id:
            return None, False
        options = list(choice.options)
        if not choice_matches_answer(options, answer):
            return None, True
        question_type = "choose" if len(options) > 1 else "confirm"
        return _choice_out(history_id, choice.kind, "crm_agent", question_type, options), False
    pending = next_state.pending
    if pending is None or pending.asked_history_id != history_id:
        return None, False
    options = website_options(pending)
    # Câu hỏi model ở cuối câu trả lời chung (không chặn): chỉ gợi ý khi có ít nhất 2 ứng viên (Q3).
    if not options or (not pending.blocking and len(options) < 2):
        return None, False
    return _choice_out(history_id, "model", "website_qa", pending.question_type, options), False
