"""CRM v1. Amounts are JSON numbers in both currencies, computed on the server."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .history import ChatChannel, ChatStatus, TurnUsageInfo
from .security.principal import TurnOrigin

Month = Annotated[str, Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")]
Quality = Literal["recorded", "estimated", "incomplete"]


class Money(BaseModel):
    usd: float
    vnd: float


class BudgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_usd: Decimal | None = Field(
        gt=0, max_digits=12, decimal_places=2, description="Positive USD, up to 2 decimals. Null clears this budget."
    )


class Budget(BaseModel):
    month: Month
    origin: TurnOrigin
    usd_to_vnd_rate: float
    amount: Money | None
    updated_at: AwareDatetime | None


class CostTotals(BaseModel):
    turns: int
    cost: Money
    estimated_turns: int
    incomplete_turns: int


class DayCost(CostTotals):
    date: date


class ChannelCost(CostTotals):
    channel: ChatChannel
    share_pct: float | None


class CostSummary(BaseModel):
    month: Month
    origin: TurnOrigin
    as_of: AwareDatetime
    through_date: date
    days_in_month: int
    total: CostTotals
    daily: list[DayCost]
    channels: list[ChannelCost]
    average_per_turn: Money | None
    average_per_day: Money
    budget: Budget
    remaining: Money | None
    used_pct: float | None
    forecast: Money | None
    forecast_remaining: Money | None


class CostTurn(BaseModel):
    history_id: UUID
    session_id: UUID
    created_at: AwareDatetime
    channel: ChatChannel
    status: ChatStatus
    model: str | None
    input_tokens: int
    output_tokens: int
    usage: TurnUsageInfo | None
    cost: Money | None
    quality: Quality
    has_trace: bool


class CostHistory(BaseModel):
    month: Month
    origin: TurnOrigin
    day: int | None
    channel: ChatChannel | None
    usd_to_vnd_rate: float
    total: CostTotals
    items: list[CostTurn]
    next_cursor: str | None


class CostStep(BaseModel):
    kind: Literal["llm", "embedding"]
    model: str | None
    duration_ms: float | None
    status: str
    input_tokens: int | None
    output_tokens: int | None
    cached_input_tokens: int | None
    estimated: bool


class CostTrace(BaseModel):
    history_id: UUID
    session_id: UUID
    channel: ChatChannel
    duration_ms: int
    dropped_spans: int
    steps: list[CostStep]


class CostErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class CostError(BaseModel):
    detail: CostErrorDetail


class BalanceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    kind: Literal["reconcile", "topup"]
    amount_usd: Decimal = Field(max_digits=14, decimal_places=6)
    effective_at: AwareDatetime
    threshold_usd: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=6)


class CreditBalance(BaseModel):
    as_of: AwareDatetime
    usd_to_vnd_rate: float
    status: Literal["unset", "ok", "low", "depleted"]
    reconciled_at: AwareDatetime | None
    opening: Money | None
    topups: Money
    spent: Money
    estimated_balance: Money | None
    threshold: Money | None
    incomplete_turns: int
    estimated_turns: int
