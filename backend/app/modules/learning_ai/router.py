"""HTTP transport cho luồng học tri thức. Chỉ được include khi LEARNING_API_ENABLED=true.

Hiện chạy tới bước nạp hội thoại CRM → lọc → privacy; Segmenter/Extractor và lưu job
chưa được nối. Response chỉ chứa text đã che.
"""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.dependencies import get_learning_service, get_support_chat_repository
from app.modules.chatbot.dependencies import request_id_of
from app.modules.chatbot.routers.sse import error_response
from app.modules.learning_ai.repositories.support_chat_repository import SupportChatRepository
from app.modules.learning_ai.ingestion.service import IngestionStatus, LearningIngestionService
from app.modules.learning_ai.schemas.api import (
    LearnRequest,
    LearnResponse,
    SupportChatMessage,
    SupportChatMessagesResponse,
    SupportChatSession,
    SupportChatSessionCreate,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["learning_ai"])


@router.get("/support-chat/sessions", response_model=list[SupportChatSession])
async def list_support_chat_sessions(
    request: Request,
    repository: SupportChatRepository = Depends(get_support_chat_repository),
) -> list[SupportChatSession] | JSONResponse:
    try:
        sessions = await repository.list_sessions()
        logger.debug("support chat sessions listed count=%d", len(sessions))
    except SQLAlchemyError:
        logger.exception("support chat session list failed request_id=%s", request_id_of(request))
        return error_response(request, 503, "database_unavailable", "Conversations could not be loaded.")
    return [
        SupportChatSession(
            session_id=session.session_id,
            product_models=session.product_models,
            created_at=session.created_at,
        )
        for session in sessions
    ]



@router.post("/support-chat/sessions", response_model=SupportChatSession, status_code=201)
async def create_support_chat_session(
    request: Request,
    payload: SupportChatSessionCreate,
    repository: SupportChatRepository = Depends(get_support_chat_repository),
) -> SupportChatSession | JSONResponse:
    try:
        session = await repository.create_session(product_models=list(payload.product_models))
    except SQLAlchemyError:
        logger.exception("support chat session creation failed request_id=%s", request_id_of(request))
        return error_response(request, 503, "database_unavailable", "Conversation could not be created.")
    return SupportChatSession(
        session_id=session.session_id,
        product_models=session.product_models,
        created_at=session.created_at,
    )


@router.get("/support-chat/sessions/{session_id}/messages", response_model=SupportChatMessagesResponse)
async def list_support_chat_messages(
    request: Request,
    session_id: UUID,
    repository: SupportChatRepository = Depends(get_support_chat_repository),
) -> SupportChatMessagesResponse | JSONResponse:
    request_id = request_id_of(request)
    try:
        messages = await repository.list_for_session(session_id=session_id)
        session = await repository.get_session(session_id=session_id)
        logger.debug("support chat messages listed session_id=%s count=%d", session_id, len(messages))
    except SQLAlchemyError:
        logger.exception("support chat message list failed request_id=%s session_id=%s", request_id, session_id)
        return error_response(request, 503, "database_unavailable", "Conversation messages could not be loaded.")
    if session is None:
        return error_response(request, 404, "session_not_found", "No support conversation found for this session.")
    return SupportChatMessagesResponse(
        session_id=session_id,
        messages=[
            SupportChatMessage(
                id=message.id,
                session_id=message.session_id,
                message_no=message.message_no,
                sender_role=message.sender_role,
                message_text=message.message_text,
                created_at=message.created_at,
            )
            for message in messages
        ],
    )


@router.post("/ai/learning", response_model=LearnResponse)
async def submit_learning(
    request: Request,
    payload: LearnRequest,
    service: LearningIngestionService | None = Depends(get_learning_service),
) -> LearnResponse | JSONResponse:
    request_id = request_id_of(request)
    if service is None:
        return error_response(request, 503, "privacy_provider_not_configured",
                              "Learning service is not configured. Set OLLAMA_BASE_URL and OLLAMA_MODEL.")

    logger.info("learning request request_id=%s session_id=%s retry_failed=%s",
                request_id, payload.session_id, payload.retry_failed)
    try:
        result = await service.prepare(payload.session_id)
    except (SQLAlchemyError, OSError):
        logger.exception("learning request request_id=%s failed to read conversation", request_id)
        return error_response(request, 503, "database_unavailable",
                              "Conversation could not be loaded. Please try again.")
    except Exception:
        logger.exception("learning request request_id=%s failed", request_id)
        return error_response(request, 500, "internal_error", "Learning request failed.")

    if result.status == IngestionStatus.NOT_FOUND:
        return error_response(request, 404, "session_not_found", "No support conversation found for this session.")
    if result.status == IngestionStatus.PRIVACY_UNAVAILABLE:
        return error_response(request, 503, "privacy_check_unavailable",
                              "Privacy check could not be completed. The conversation was not processed.")

    response = LearnResponse.from_result(result, request_id)
    return JSONResponse(content=response.model_dump(mode="json"), headers={"X-Request-ID": request_id})
