"""Các endpoint server-to-server của widget CRM và integration callback riêng."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_chat_db_session
from sqlalchemy.exc import SQLAlchemyError
from app.modules.chatbot.dependencies import (
    api_error, get_crm_principal, get_review_callback_principal, request_id_of,
)
from app.modules.chatbot.repositories.chat_session_repository import ChatSessionRepository
from app.modules.chatbot.repositories.history_repository import HistoryRepository
from app.modules.chatbot.schemas.security.principal import PrincipalContext

from .repositories.reviews import ReviewRepository
from .review.drafts import DraftService
from .schemas.drafts import (
    Clarify, ComposeDraft, DraftAction, DraftCancelled, DraftContext, DraftPreview, DraftResult, DraftScope,
)
from .review.feedback import FeedbackService, ReviewError
from .schemas.feedback import (
    Feedback, PendingReview, ReviewAccess, ReviewDecision, ReviewLookup, ReviewResult, ReviewUpdate,
    WidgetDecision, WidgetIdentity,
)

router = APIRouter(prefix="/chat/crm/reviews", tags=["crm-reviews"])


def feedback_service(request: Request, db: AsyncSession = Depends(get_chat_db_session)):
    try:
        yield FeedbackService(ReviewRepository(db), HistoryRepository(db),
                              ChatSessionRepository(db, lease_s=settings.chat_turn_lease_s),
                              getattr(request.app.state, "learning_privacy_pipeline", None),
                              getattr(request.app.state, "chatbot_provider", None))
    except ReviewError as exc:
        raise api_error(exc.status, exc.code, "Review request cannot be processed.", request_id_of(request)) from None
    except SQLAlchemyError:
        raise api_error(503, "database_unavailable", "Review storage unavailable.", request_id_of(request)) from None


@router.post("", response_model=ReviewResult)
async def submit_feedback(payload: Feedback, principal: PrincipalContext = Depends(get_crm_principal),
                          service: FeedbackService = Depends(feedback_service)):
    return await service.submit(principal.acting_for(payload.user_id), payload)


def draft_service(request: Request, service: FeedbackService = Depends(feedback_service)):
    provider = getattr(request.app.state, "review_editor", getattr(request.app.state, "chatbot_provider", None))
    return DraftService(service, provider)


@router.post("/drafts", response_model=DraftPreview | Clarify)
async def prepare_draft(payload: ComposeDraft, principal: PrincipalContext = Depends(get_crm_principal),
                        service: DraftService = Depends(draft_service)):
    return await service.prepare(principal.acting_for(payload.user_id), payload)


@router.post("/drafts/context", response_model=DraftContext, response_model_exclude_unset=True)
async def draft_context(payload: DraftScope, principal: PrincipalContext = Depends(get_crm_principal),
                        service: DraftService = Depends(draft_service)):
    return await service.prepare(principal.acting_for(payload.user_id), payload)


@router.post("/drafts/{draft_id}/confirm", response_model=DraftResult)
async def confirm_draft(draft_id: UUID, payload: DraftAction,
                        principal: PrincipalContext = Depends(get_crm_principal),
                        service: DraftService = Depends(draft_service)):
    return await service.confirm(principal.acting_for(payload.user_id), draft_id, payload)


@router.post("/drafts/{draft_id}/cancel", response_model=DraftCancelled)
async def cancel_draft(draft_id: UUID, payload: DraftAction,
                       principal: PrincipalContext = Depends(get_crm_principal),
                       service: DraftService = Depends(draft_service)):
    return await service.cancel(principal.acting_for(payload.user_id), draft_id, payload)


@router.post("/status", response_model=list[ReviewUpdate], response_model_exclude_none=True)
async def review_status(payload: ReviewLookup,
                        principal: PrincipalContext = Depends(get_crm_principal),
                        service: FeedbackService = Depends(feedback_service)):
    return await service.updates(principal.acting_for(payload.user_id), payload)


@router.post("/{history_id}/decision", response_model=ReviewResult)
async def review_decision(history_id: UUID, payload: ReviewDecision,
                          principal: PrincipalContext = Depends(get_review_callback_principal),
                          service: FeedbackService = Depends(feedback_service)):
    return await service.decide(principal, history_id, payload)


@router.post("/access", response_model=ReviewAccess, response_model_exclude_none=True)
async def review_access(payload: WidgetIdentity, principal: PrincipalContext = Depends(get_crm_principal),
                        service: FeedbackService = Depends(feedback_service)):
    return service.access(principal.acting_for(payload.user_id))


@router.post("/pending", response_model=list[PendingReview])
async def pending_reviews(payload: WidgetIdentity, principal: PrincipalContext = Depends(get_crm_principal),
                          service: FeedbackService = Depends(feedback_service)):
    return await service.pending(principal.acting_for(payload.user_id))


@router.post("/{history_id}/resolve", response_model=ReviewResult)
async def widget_decision(history_id: UUID, payload: WidgetDecision,
                          principal: PrincipalContext = Depends(get_crm_principal),
                          service: FeedbackService = Depends(feedback_service)):
    return await service.decide_widget(principal.acting_for(payload.user_id), history_id, payload)
