"""Reporting reads authorized chat turns, never the conversation rollup or a sum of spans."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from types import SimpleNamespace

from sqlalchemy import Date, Numeric, and_, case, cast, delete, func, or_, select, text, true, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.cost import ChatCostBudget
from app.db.models.history import ChatHistory as H
from app.db.models.session import ChatSession
from app.db.models.trace import ChatTrace
from app.modules.chatbot.schemas.security.principal import FLOW_TEST_SUBJECT, FLOW_TEST_TENANT, TurnOrigin
from app.modules.chatbot.services.conversation_filters import ConversationFilters


@dataclass(frozen=True)
class CostScope:
    tenant: str
    origin: TurnOrigin
    report_after: datetime | None = None
    include_qs_widget: bool = False


@dataclass(frozen=True)
class _Source(CostScope):
    widget: bool = False

    @property
    def options(self):
        return {"schema_translate_map": {"public": "qs_crm_dev"}} if self.widget else {}


def _sources(scope: CostScope):
    # Only this fixed live mapping is authorized. Never translate budget or balance writes.
    yield _Source(scope.tenant, scope.origin, scope.report_after)
    if scope.include_qs_widget and scope.tenant == "qs_technology" and scope.origin == "live":
        yield _Source("qs_crm_dev", "live", scope.report_after, widget=True)


_usage = H.retrieval_snapshot["usage"]
_unpriced = _usage["unpriced_models"].astext.not_in(("[]", "null"))
_quality = case(
    (or_(H.cost_usd.is_(None), _unpriced), "incomplete"),
    (and_(_usage["source"].astext == "trace",
          func.coalesce(_usage["estimated_calls"].astext, "0") == "0"), "recorded"),
    else_="estimated",
)
_trace_match = and_(ChatTrace.session_id == H.session_id, ChatTrace.history_id == H.id,
                    ChatTrace.channel == H.channel)


def _scoped(scope: _Source, *fields):
    test = scope.origin == "test"
    query = select(*fields).select_from(H).join(ChatSession, ChatSession.id == H.session_id).where(
        ChatSession.tenant_id == (FLOW_TEST_TENANT if test else scope.tenant),
        ChatSession.channel == H.channel,
        H.channel.in_(("crm", "website")),
        H.origin == scope.origin,
        # Không tính lượt chặn trước AI, trả lời cố định hoặc nhân viên xử lý.
        or_(H.cost_usd > 0, H.input_tokens > 0, H.output_tokens > 0, _unpriced,
            _usage["llm_calls"].astext.op("~")("^[1-9][0-9]*$"),
            _usage["embedding_tokens"].astext.op("~")("^[1-9][0-9]*$")),
    )
    if scope.widget:
        query = query.where(H.channel == "crm")
    return query.where(ChatSession.subject_id == FLOW_TEST_SUBJECT) if test else query


def _report(scope, *fields):
    query = _scoped(scope, *fields)
    return query.where(H.created_at > scope.report_after) if scope.report_after else query


def _filtered(scope, filters: ConversationFilters, *fields):
    query = _report(scope, *fields).where(H.created_at >= filters.start, H.created_at < filters.end)
    return query.where(H.channel == filters.channel) if filters.channel else query


def _totals():
    return (
        func.count().label("turns"), func.coalesce(func.sum(H.cost_usd), 0).label("usd"),
        func.count().filter(_quality == "estimated").label("estimated_turns"),
        func.count().filter(_quality == "incomplete").label("incomplete_turns"),
    )


class CostRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def breakdown(self, scope: CostScope, filters: ConversationFilters):
        day = cast(func.timezone("Asia/Ho_Chi_Minh", H.created_at), Date).label("day")
        rows = []
        for source in _sources(scope):
            query = _filtered(source, filters, day, H.channel, *_totals()).group_by(day, H.channel)
            rows.extend((await self.db.execute(query, execution_options=source.options)).all())
        return rows

    async def page(self, scope: CostScope, filters: ConversationFilters,
                   before: tuple[datetime, UUID] | None, limit: int):
        totals, items = [], []
        for source in _sources(scope):
            total, page = await self._source_page(source, filters, before, limit)
            totals.append(total)
            items.extend(page)
        items.sort(key=lambda row: (row.created_at, row.id), reverse=True)
        return SimpleNamespace(
            turns=sum(t.turns for t in totals), usd=sum(t.usd for t in totals),
            estimated_turns=sum(t.estimated_turns for t in totals),
            incomplete_turns=sum(t.incomplete_turns for t in totals),
        ), items[:limit + 1]

    async def _source_page(self, scope: _Source, filters, before, limit):
        # One snapshot for the filtered totals and page, even when the cursor is past the last row.
        totals = _filtered(scope, filters, *_totals()).subquery()
        page = _filtered(
            scope, filters, H.id, H.session_id, H.channel, H.status, H.model, H.created_at,
            H.input_tokens, H.output_tokens, H.cost_usd, _quality.label("quality"),
            _usage.label("usage"), select(ChatTrace.id).where(_trace_match).exists().label("has_trace"),
        )
        if before:
            page = page.where(tuple_(H.created_at, H.id) < tuple_(*before))
        page = page.order_by(H.created_at.desc(), H.id.desc()).limit(limit + 1).subquery()
        query = select(totals, page).select_from(totals.outerjoin(page, true())).order_by(
            page.c.created_at.desc(), page.c.id.desc()
        )
        rows = (await self.db.execute(query, execution_options=scope.options)).all()
        return rows[0], [row for row in rows if row.id is not None]

    async def trace(self, scope: CostScope, history_id: UUID) -> ChatTrace | None:
        for source in _sources(scope):
            query = (_report(source, ChatTrace).join(ChatTrace, _trace_match)
                     .where(H.id == history_id).order_by(ChatTrace.created_at.desc(), ChatTrace.id.desc()).limit(1))
            row = (await self.db.execute(query, execution_options=source.options)).scalar_one_or_none()
            if row is not None:
                return row
        return None

    async def budget(self, scope: CostScope, start: date) -> ChatCostBudget | None:
        return await self.db.get(ChatCostBudget, (scope.tenant, start, scope.origin))

    async def balance_snapshot(self, tenant: str, until: datetime):
        return (await self.db.execute(text("""
            select b.effective_at, b.amount_usd, b.threshold_usd,
                (select coalesce(sum(t.amount_usd),0) from public.chat_cost_balance_entries t
                 where t.tenant_id=b.tenant_id and t.kind='topup'
                   and t.effective_at>b.effective_at and t.effective_at<=:until) as topups
            from public.chat_cost_balance_entries b
            where b.tenant_id=:tenant and b.kind='reconcile' and b.effective_at<=:until
            order by b.effective_at desc, b.recorded_at desc limit 1
        """), {"tenant": tenant, "until": until})).first()

    async def balance_spend(self, scope: CostScope, start: datetime, until: datetime):
        # Use stored prices. Remove known Claude charges even on mixed-model turns.
        other = select(func.sum(cast(text("m->>'cost_usd'"), Numeric))).select_from(
            func.jsonb_array_elements(case(
                (func.jsonb_typeof(_usage["by_model"]) == "array", _usage["by_model"]),
                else_=text("'[]'::jsonb"),
            )).alias("m")
        ).where(text("m->>'model' like 'claude-%'")).correlate(H).scalar_subquery()
        rows = []
        for source in _sources(scope):
            query = _scoped(source, func.coalesce(func.sum(func.greatest(
                0, H.cost_usd - func.coalesce(other, 0))), 0).label("spent"), *_totals()[2:])
            query = query.where(H.created_at > start, H.created_at <= until)
            rows.append((await self.db.execute(query, execution_options=source.options)).one())
        return SimpleNamespace(
            spent=sum(r.spent for r in rows), estimated_turns=sum(r.estimated_turns for r in rows),
            incomplete_turns=sum(r.incomplete_turns for r in rows),
        )

    async def commit_balance(self):
        await self.db.commit()

    async def lock_balance(self, tenant: str, event_id: UUID):
        await self.db.execute(text("select pg_advisory_xact_lock(hashtextextended(:tenant, 52712))"),
                              {"tenant": tenant})
        return (await self.db.execute(text("""
            select kind, amount_usd, effective_at, threshold_usd from public.chat_cost_balance_entries
            where tenant_id=:tenant and event_id=:event_id
        """), {"tenant": tenant, "event_id": event_id})).first()

    async def add_balance_entry(self, tenant, key_id, event):
        await self.db.execute(text("""
            insert into public.chat_cost_balance_entries
            (tenant_id, key_id, event_id, kind, amount_usd, effective_at, threshold_usd)
            values (:tenant, :key_id, :event_id, :kind, :amount_usd, :effective_at, :threshold_usd)
        """), {"tenant": tenant, "key_id": key_id, **event.model_dump()})

    async def set_budget(self, scope: CostScope, start: date, amount: Decimal | None, key_id: str):
        key = dict(tenant_id=scope.tenant, month_start=start, origin=scope.origin)
        if amount is None:
            await self.db.execute(delete(ChatCostBudget).filter_by(**key))
        else:
            values = dict(amount_usd=amount, updated_by_key_id=key_id, updated_at=func.now())
            query = insert(ChatCostBudget).values(**key, **values)
            await self.db.execute(query.on_conflict_do_update(
                index_elements=list(key), set_=values,
                where=ChatCostBudget.amount_usd != amount,
            ))
        result = await self.budget(scope, start)
        # Chỉ trả thành công sau khi đã xác nhận được commit.
        await self.db.commit()
        return result
