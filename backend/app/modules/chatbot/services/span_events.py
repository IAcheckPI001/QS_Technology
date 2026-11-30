"""Event SSE `span`: mốc mở/đóng của từng span cho sơ đồ chạy thời gian thực của Quản lý luồng (D-016, B4).

Chỉ phát trên route lượt thử (`/workspace/flow-tests/*`, `stream_chat(span_events=True)`); route chat thật không
bật nên chuỗi event của widget và CRM không đổi. Bộ nghe gắn qua `core.tracing.listen` theo từng request (contextvars),
không lan sang lượt khác chạy song song.

Payload chỉ là metadata của trace (đã cắt ngắn ở `Span.set`): không có câu hỏi, câu trả lời, prompt hay dữ liệu CRM.
Span gốc (`chat.request`) và các span trước/sau stream (mở phiên, giữ/nhả phiên) không có event; client đọc trace đầy
đủ qua `GET /chatbot/sessions/{id}/trace?history_id=` sau event `done`.

Contract: docs/ai/api_guidelines.md (event `span`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from app.core.tracing import Span

SpanEvent = dict[str, Any]


class SpanEmitter:
    """Bộ nghe span → event `span`. `put` nhận dict event (đồng bộ, không chặn)."""

    def __init__(self, put: Callable[[SpanEvent], None]) -> None:
        self._put = put

    def __call__(self, phase: Literal["start", "end"], span: Span) -> None:
        if not span.span_id:   # span rời (không thuộc trace) hoặc bị bỏ vì vượt trần span
            return
        event: SpanEvent = {
            "phase": phase,
            "span_id": span.span_id,
            "parent_id": span.parent_id,
            "name": span.name,
            "kind": span.kind,
            "start_ms": round(span.start_ms, 1),
            "attributes": dict(span.attributes),
        }
        if phase == "end":
            event["duration_ms"] = round(span.duration_ms, 1) if span.duration_ms is not None else None
            event["status"] = span.status
        self._put(event)
