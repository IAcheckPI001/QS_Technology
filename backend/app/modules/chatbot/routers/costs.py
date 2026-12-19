"""Read-only cost reporting for CRM plus a separately authorized budget update."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError

from app.modules.chatbot.dependencies import get_cost_manager, get_cost_report, request_id_of
from app.modules.chatbot.routers.sse import error_response
from app.modules.chatbot.schemas.costs import BalanceUpdate, CreditBalance, Budget, BudgetUpdate, CostError, CostHistory, CostSummary, CostTrace, Month
from app.modules.chatbot.schemas.history import ChatChannel
from app.modules.chatbot.schemas.security.principal import PrincipalContext
from app.modules.chatbot.services.conversation_filters import ConversationQueryError
from app.modules.chatbot.services.cost_report import BalanceConflict, CostReport

logger = logging.getLogger(__name__)


class CostRoute(APIRoute):
    """One error contract for this router, including validation of the request body."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def run(request: Request):
            try:
                response = await handle(request)
            except RequestValidationError:
                return error_response(request, 422, "invalid_cost_request", "Check the report parameters or budget.")
            except ConversationQueryError as error:
                return error_response(request, 422, error.code, error.message)
            except BalanceConflict as error:
                return error_response(request, 409, "balance_conflict", str(error))
            except SQLAlchemyError:
                logger.exception("Cost database unavailable (request_id=%s)", request_id_of(request))
                return error_response(request, 503, "database_unavailable", "Cost data is temporarily unavailable.")
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return run


router = APIRouter(
    prefix="/chatbot/costs", tags=["crm-costs"], route_class=CostRoute,
    responses={code: {"model": CostError} for code in (401, 403, 422, 503)},
)
Report = Annotated[CostReport, Depends(get_cost_report)]


@router.get("/summary", response_model=CostSummary)
async def cost_summary(month: Month, report: Report):
    return await report.summary(month)


@router.get("/history", response_model=CostHistory)
async def cost_history(
    month: Month,
    report: Report,
    day: int | None = Query(None, ge=1, le=31),
    channel: ChatChannel | None = None,
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = Query(None, min_length=1, max_length=512),
):
    return await report.history(month, day, channel, limit, cursor)


@router.get("/history/{history_id}/trace", response_model=CostTrace, responses={404: {"model": CostError}})
async def cost_trace(request: Request, history_id: UUID, report: Report):
    trace = await report.trace(history_id)
    if trace is None:
        return error_response(request, 404, "trace_not_found", "No trace found for this turn.")
    return trace


@router.get("/budget", response_model=Budget)
async def cost_budget(month: Month, report: Report):
    return await report.budget(month)


@router.put("/budget", response_model=Budget)
async def update_cost_budget(
    month: Month, body: BudgetUpdate, report: Report, manager: PrincipalContext = Depends(get_cost_manager),
):
    return await report.set_budget(month, body.amount_usd, manager.credential_id)


@router.get("/balance", response_model=CreditBalance)
async def get_balance(report: Report):
    return await report.balance()


@router.put("/balance", response_model=CreditBalance, responses={409: {"model": CostError}})
async def update_balance(
    body: BalanceUpdate, report: Report, manager: PrincipalContext = Depends(get_cost_manager),
):
    return await report.balance(body, manager.credential_id)
