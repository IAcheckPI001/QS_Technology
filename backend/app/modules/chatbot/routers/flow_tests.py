"""Lượt thử của Quản lý luồng (D-016, B3): POST /workspace/flow-tests/{website,crm}.

Chỉ mount khi FLOW_TEST_ENABLED (mặc định tắt; chưa có xác thực Workspace B1, TR-16). Route chỉ làm transport:
dựng principal thử, đặt `RequestContext.origin = "test"`, rồi gọi đúng đường của chat thật (`chat._chat`: phiên,
khoá phiên, trace, SSE, `ChatbotService`). Không sửa route `/chat/website`, `/chat/crm`.

Body giống route thật (`WebsiteChatIn`, `CRMChatIn`); với CRM, `crm_access_token` do màn Quản lý luồng gửi
(D-016: token kiểm thử trong `.env` frontend). Lượt thử ghi `chat_history.origin = 'test'`, nên Lịch sử và số liệu
Workspace mặc định bỏ qua.

Stream có thêm event `span` (mốc mở/đóng từng span, `services/span_events.py`) để vẽ sơ đồ chạy thời gian thực.

Người thử: header `X-Flow-Tester` (Workspace gửi tài khoản đang đăng nhập), không có thì địa chỉ client. Chỉ dùng
để giới hạn mỗi người một lượt; chưa phải xác thực.
"""

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.core.config import settings
from app.modules.chatbot.adapters.crm import crm_to_inbound
from app.modules.chatbot.adapters.website import website_to_inbound
from app.modules.chatbot.dependencies import (
    get_chatbot_service,
    get_idempotency_key,
    get_request_context,
    get_session_access_service,
    get_trace_repository,
    get_turn_lease,
)
from app.modules.chatbot.repositories.trace_repository import TraceRepository
from app.modules.chatbot.routers.chat import _chat
from app.modules.chatbot.routers.sse import error_response
from app.modules.chatbot.schemas.channels import CRMChatIn, WebsiteChatIn
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.security.principal import PrincipalContext, RequestContext
from app.modules.chatbot.services import ChatbotService, SessionAccessService, SessionTurnLease
from app.modules.chatbot.services.flow_test_slots import FlowTestSlots

logger = logging.getLogger(__name__)
router = APIRouter(tags=["workspace-flow-tests"])

# Chủ phiên của mọi lượt thử: tách hẳn khỏi phiên của website backend và CRM backend thật.
FLOW_TEST_SUBJECT = "workspace_flow_test"
FLOW_TEST_TENANT = "workspace"

_slots: FlowTestSlots | None = None


def get_flow_test_slots() -> FlowTestSlots:
    global _slots
    if _slots is None:
        _slots = FlowTestSlots(
            max_total=settings.flow_test_max_concurrent,
            max_per_tester=settings.flow_test_max_per_tester,
        )
    return _slots


def flow_test_principal() -> PrincipalContext:
    return PrincipalContext(
        subject_id=FLOW_TEST_SUBJECT,
        principal_type="service",
        tenant_id=FLOW_TEST_TENANT,
        authn_method="workspace_flow_test",
        credential_id="flow-test",
    )


def _as_test(request_context: RequestContext) -> RequestContext:
    return request_context.model_copy(update={"origin": "test"})


def _tester(request: Request, header: str | None) -> str:
    if header and header.strip():
        return header.strip()[:128]
    return request.client.host if request.client else "unknown"


async def _guarded(
    request: Request,
    slots: FlowTestSlots,
    tester: str,
    request_id: str,
    run: Callable[[], Awaitable[StreamingResponse | JSONResponse]],
) -> StreamingResponse | JSONResponse:
    """Giữ một chỗ lượt thử trong suốt stream; hết chỗ → 429 flow_test_busy."""
    slot = slots.try_acquire(tester)
    if slot is None:
        return error_response(
            request,
            429,
            "flow_test_busy",
            "Too many test runs are in progress. Wait for the current run to finish and try again.",
            request_id,
        )
    try:
        response = await run()
    except BaseException:
        slots.release(slot)
        raise
    if not isinstance(response, StreamingResponse):
        slots.release(slot)
        return response

    original = response.body_iterator

    async def body():
        try:
            async for chunk in original:
                yield chunk
        finally:
            slots.release(slot)

    response.body_iterator = body()
    return response


@router.post("/workspace/flow-tests/website", response_model=None)
async def flow_test_website(
    request: Request,
    payload: WebsiteChatIn,
    request_context: RequestContext = Depends(get_request_context(ChannelType.WEBSITE)),
    idempotency_key: UUID | None = Depends(get_idempotency_key),
    sessions: SessionAccessService = Depends(get_session_access_service),
    turn_lease: SessionTurnLease = Depends(get_turn_lease),
    service: ChatbotService | None = Depends(get_chatbot_service),
    trace_store: TraceRepository | None = Depends(get_trace_repository),
    slots: FlowTestSlots = Depends(get_flow_test_slots),
    flow_tester: str | None = Header(default=None, alias="X-Flow-Tester"),
) -> StreamingResponse | JSONResponse:
    context = _as_test(request_context)
    return await _guarded(
        request, slots, _tester(request, flow_tester), context.request_id,
        lambda: _chat(
            request, service, sessions, turn_lease, trace_store, flow_test_principal(), context, payload.session_id,
            lambda session_id, message_id: website_to_inbound(
                payload, session_id=session_id, message_id=message_id,
                idempotency_key=idempotency_key, request_context=context,
            ),
            span_events=True,
        ),
    )


@router.post("/workspace/flow-tests/crm", response_model=None)
async def flow_test_crm(
    request: Request,
    payload: CRMChatIn,
    request_context: RequestContext = Depends(get_request_context(ChannelType.CRM)),
    idempotency_key: UUID | None = Depends(get_idempotency_key),
    sessions: SessionAccessService = Depends(get_session_access_service),
    turn_lease: SessionTurnLease = Depends(get_turn_lease),
    service: ChatbotService | None = Depends(get_chatbot_service),
    trace_store: TraceRepository | None = Depends(get_trace_repository),
    slots: FlowTestSlots = Depends(get_flow_test_slots),
    flow_tester: str | None = Header(default=None, alias="X-Flow-Tester"),
) -> StreamingResponse | JSONResponse:
    context = _as_test(request_context)
    principal = flow_test_principal().acting_for(payload.user_id, payload.crm_access_token)
    return await _guarded(
        request, slots, _tester(request, flow_tester), context.request_id,
        lambda: _chat(
            request, service, sessions, turn_lease, trace_store, principal, context, payload.session_id,
            lambda session_id, message_id: crm_to_inbound(
                payload, session_id=session_id, message_id=message_id,
                idempotency_key=idempotency_key, request_context=context,
            ),
            span_events=True,
        ),
    )
