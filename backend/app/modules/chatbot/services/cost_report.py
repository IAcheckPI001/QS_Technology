"""CRM cost reporting. Sum recorded amounts first, round only for presentation."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from types import SimpleNamespace
from uuid import UUID

from app.modules.chatbot.repositories.cost_repository import CostRepository, CostScope
from app.modules.chatbot.schemas.costs import (
    BalanceUpdate, CreditBalance, Budget, ChannelCost, CostHistory, CostStep, CostSummary, CostTotals, CostTrace, CostTurn, DayCost, Money,
)
from app.modules.chatbot.schemas.history import ChatChannel
from app.modules.chatbot.services.conversation_filters import (
    VN_TZ, ConversationQueryError, build_filters, decode_cursor, encode_cursor,
)
from app.modules.chatbot.services.turn_sources import usage_info


class BalanceConflict(ValueError):
    pass


def month_start(month: str) -> date:
    return date.fromisoformat(month + "-01")


def period(start: date, today: date, day: int | None = None) -> tuple[date, date, int]:
    days = monthrange(start.year, start.month)[1]
    end = min(today, start.replace(day=days))
    if start > end or day is not None and not 1 <= day <= end.day:
        raise ConversationQueryError("invalid_date_range", "Choose an existing date up to today in Vietnam.")
    if day is not None:
        start = end = start.replace(day=day)
    return start, end, days


def _rounded(value: Decimal, places: int = 2) -> float:
    return float(value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def _turn(row, cost: Money | None) -> CostTurn:
    # Dùng chung cách đọc bản ghi cũ của /history, không lấy câu hỏi, câu trả lời hoặc nguồn.
    usage = usage_info(SimpleNamespace(retrieval_snapshot={"usage": row.usage},
                                       input_tokens=row.input_tokens, output_tokens=row.output_tokens))
    return CostTurn(
        history_id=row.id, session_id=row.session_id, channel=row.channel, status=row.status,
        created_at=row.created_at.astimezone(VN_TZ), model=row.model, cost=cost,
        input_tokens=row.input_tokens, output_tokens=row.output_tokens, usage=usage,
        quality=row.quality, has_trace=row.has_trace,
    )


class CostReport:
    def __init__(self, repo: CostRepository, scope: CostScope, rate: float, now: datetime):
        self.repo = repo
        self.scope = scope
        self.rate = Decimal(str(rate))
        self.now = now.astimezone(VN_TZ)

    def money(self, usd: Decimal) -> Money:
        return Money(usd=_rounded(usd, 8), vnd=_rounded(usd * self.rate))

    def _totals(self, rows) -> CostTotals:
        return CostTotals(
            turns=sum(r.turns for r in rows),
            cost=self.money(sum((r.usd for r in rows), Decimal(0))),
            estimated_turns=sum(r.estimated_turns for r in rows),
            incomplete_turns=sum(r.incomplete_turns for r in rows),
        )

    def _budget(self, month: str, row) -> Budget:
        return Budget(
            month=month, origin=self.scope.origin, usd_to_vnd_rate=float(self.rate),
            amount=self.money(row.amount_usd) if row else None, updated_at=row.updated_at if row else None,
        )

    async def balance(self, event: BalanceUpdate | None = None, key_id: str | None = None) -> CreditBalance:
        if self.scope.origin != "live":
            raise ConversationQueryError("invalid_cost_request", "Balance requires live data.")
        tenant = self.scope.tenant
        if event:
            if not key_id or event.effective_at > self.now or (
                event.kind == "topup" and (event.amount_usd <= 0 or event.threshold_usd is not None)
            ):
                raise ConversationQueryError("invalid_cost_request", "Check amount, timestamp and threshold.")
            if event.kind == "reconcile" and event.threshold_usd is None:
                event = event.model_copy(update={"threshold_usd": Decimal(5)})
            previous = await self.repo.lock_balance(tenant, event.event_id)
            if previous is not None:
                if tuple(previous) != (event.kind, event.amount_usd, event.effective_at, event.threshold_usd):
                    raise BalanceConflict("Event ID already used with different data.")
            else:
                current = await self.repo.balance_snapshot(tenant, datetime.max.replace(tzinfo=VN_TZ))
                if current is None and event.kind == "topup":
                    raise BalanceConflict("Set the opening balance first.")
                if current and event.effective_at <= current.effective_at:
                    raise BalanceConflict("Choose a time after the last reconciliation.")
                await self.repo.add_balance_entry(tenant, key_id, event)

        row = await self.repo.balance_snapshot(tenant, self.now)
        if row is None:
            return CreditBalance(
                as_of=self.now, usd_to_vnd_rate=float(self.rate), status="unset", reconciled_at=None,
                opening=None, topups=self.money(Decimal(0)), spent=self.money(Decimal(0)),
                estimated_balance=None, threshold=None, incomplete_turns=0, estimated_turns=0,
            )
        usage = await self.repo.balance_spend(self.scope, row.effective_at, self.now)
        remaining = row.amount_usd + row.topups - usage.spent
        result = CreditBalance(
            as_of=self.now, usd_to_vnd_rate=float(self.rate), reconciled_at=row.effective_at,
            opening=self.money(row.amount_usd), topups=self.money(row.topups), spent=self.money(usage.spent),
            estimated_balance=self.money(remaining), threshold=self.money(row.threshold_usd),
            status="depleted" if remaining <= 0 else "low" if remaining <= row.threshold_usd else "ok",
            incomplete_turns=usage.incomplete_turns, estimated_turns=usage.estimated_turns,
        )
        if event:
            await self.repo.commit_balance()
        return result

    async def budget(self, month: str) -> Budget:
        return self._budget(month, await self.repo.budget(self.scope, month_start(month)))

    async def set_budget(self, month: str, amount: Decimal | None, key_id: str) -> Budget:
        row = await self.repo.set_budget(self.scope, month_start(month), amount, key_id)
        return self._budget(month, row)

    async def summary(self, month: str) -> CostSummary:
        today = self.now.date()
        start, end, days = period(month_start(month), today)
        filters = build_filters(from_date=start, to_date=end, today=today, origin=self.scope.origin)
        rows = await self.repo.breakdown(self.scope, filters)
        saved = await self.repo.budget(self.scope, start)
        amount = saved.amount_usd if saved else None
        by_day, by_channel = defaultdict(list), defaultdict(list)
        for row in rows:
            by_day[row.day].append(row)
            by_channel[row.channel].append(row)
        total = self._totals(rows)
        spent = sum((r.usd for r in rows), Decimal(0))
        daily = []
        cutoff = self.scope.report_after
        first = max(start, cutoff.astimezone(VN_TZ).date()) if cutoff else start
        for i in range(first.day, end.day + 1) if first <= end else ():
            day = start.replace(day=i)
            daily.append(DayCost(date=day, **self._totals(by_day[day]).model_dump()))
        channels = []
        for channel in ("crm", "website"):
            group = by_channel[channel]
            share = _rounded(sum((r.usd for r in group), Decimal(0)) * 100 / spent) if spent else None
            channels.append(ChannelCost(channel=channel, share_pct=share, **self._totals(group).model_dump()))

        # Dự báo chỉ từ các ngày trọn vẹn (kể cả ngày 0 đồng), không thấp hơn số đã chi.
        forecast = None
        partial = cutoff is not None and start <= cutoff.astimezone(VN_TZ).date() <= end
        previous = [row for row in rows if row.day < today and not (partial and row.day == first)]
        if end == today and previous and not total.incomplete_turns:
            rate = sum(row.usd for row in previous) / (len(daily) - 1 - int(partial))
            opening_day = by_day[first] if partial else []
            projected = sum(row.usd for row in opening_day) + rate * (days - first.day + 1 - int(partial))
            forecast = max(spent, projected)
        return CostSummary(
            month=month, origin=self.scope.origin, as_of=self.now, through_date=end, days_in_month=days,
            total=total, daily=daily, channels=channels, budget=self._budget(month, saved),
            average_per_turn=self.money(spent / total.turns) if total.turns else None,
            average_per_day=self.money(spent / max(len(daily), 1)),
            remaining=self.money(amount - spent) if amount is not None else None,
            used_pct=_rounded(spent * 100 / amount) if amount is not None else None,
            forecast=self.money(forecast) if forecast is not None else None,
            forecast_remaining=self.money(amount - forecast) if amount is not None and forecast is not None else None,
        )

    async def history(self, month: str, day: int | None, channel: ChatChannel | None,
                      limit: int, cursor: str | None) -> CostHistory:
        today = self.now.date()
        start, end, _ = period(month_start(month), today, day)
        filters = build_filters(from_date=start, to_date=end, channel=channel, origin=self.scope.origin, today=today)
        before = decode_cursor(cursor, filters) if cursor is not None else None
        totals, page = await self.repo.page(self.scope, filters, before, limit)
        items = [_turn(r, self.money(r.cost_usd) if r.cost_usd is not None else None) for r in page[:limit]]
        next_cursor = None
        if len(page) > limit:
            next_cursor = encode_cursor(items[-1].created_at, items[-1].history_id, filters)
        return CostHistory(
            month=month, origin=self.scope.origin, day=day, channel=channel, usd_to_vnd_rate=float(self.rate),
            total=self._totals([totals]), items=items, next_cursor=next_cursor,
        )

    async def trace(self, history_id: UUID) -> CostTrace | None:
        row = await self.repo.trace(self.scope, history_id)
        if row is None:
            return None
        steps = []
        for span in row.trace.get("spans", []):
            if span.get("kind") not in ("llm", "embedding"):
                continue
            attrs = span.get("attributes") or {}
            steps.append(CostStep(
                kind=span["kind"], model=attrs.get("model"), duration_ms=span.get("duration_ms"),
                status=span["status"], estimated=attrs.get("usage_estimated") is True,
                input_tokens=attrs.get("input_tokens"), output_tokens=attrs.get("output_tokens"),
                cached_input_tokens=attrs.get("cached_input_tokens"),
            ))
        return CostTrace(
            history_id=history_id, session_id=row.session_id, channel=row.channel, duration_ms=row.duration_ms,
            dropped_spans=row.trace.get("summary", {}).get("dropped_spans", 0), steps=steps,
        )
