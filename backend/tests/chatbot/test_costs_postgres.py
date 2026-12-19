"""Cost endpoints and SQL against an isolated PostgreSQL cluster (QS_TEST_PG_BIN)."""

import asyncio
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db import session
from app.db.models.history import ChatHistory
from app.db.models.session import ChatSession
from app.db.models.trace import ChatTrace
from app.modules.chatbot.schemas.security.principal import COST_MANAGER
from tests.chatbot.test_costs import PREFIX, app_and_keys, headers
from tests.chatbot.test_turn_postgres import postgres  # noqa: F401


async def seed(engine, factory):
    async with engine.begin() as conn:
        for model in (ChatHistory, ChatSession, ChatTrace):
            await conn.run_sync(model.__table__.create)
        await conn.exec_driver_sql("CREATE SCHEMA qs_crm_dev")
        raw = await conn.get_raw_connection()
        sql = (Path(__file__).parents[2] / "sql/chat_costs.sql").read_text(encoding="utf8")
        sql += (Path(__file__).parents[2] / "sql/chat_cost_balance.sql").read_text(encoding="utf8")
        for _ in range(2):
            await raw.driver_connection.execute(sql)
    async with factory() as db, db.begin():
        def turn(cost, channel="crm", tenant="qs_technology", origin="live", usage=None,
                 stamp="2024-02-29T16:59:59Z", *, trace=False, tokens=30, status="completed"):
            sid, hid = uuid4(), uuid4()
            db.add(ChatSession(id=sid, tenant_id=tenant, channel=channel, principal_type="service",
                               subject_id="workspace_flow_test" if origin == "test" else channel))
            db.add(ChatHistory(id=hid, session_id=sid, channel=channel, query_origin="PRIVATE",
                               input_tokens=tokens, cost_usd=cost, origin=origin, status=status,
                               retrieval_snapshot={"usage": usage} if usage else None,
                               created_at=datetime.fromisoformat(stamp)))
            if trace:
                db.add(ChatTrace(trace_id=uuid4().hex, request_id="PRIVATE", history_id=hid,
                                 session_id=sid, channel=channel, outcome="ok", duration_ms=50, span_count=1,
                                 trace={"spans": [{"kind": "llm", "status": "ok",
                                                   "attributes": {"input_tokens": tokens, "extra": "PRIVATE"}}]}))
            return str(hid)

        ok = {"source": "trace", "llm_calls": 2, "unpriced_models": [], "estimated_calls": 0}
        own = turn(1, usage=ok, trace=True)
        other = turn(100, tenant="other", usage=ok, trace=True)
        test = turn(4, origin="test", tenant="workspace", usage=ok, trace=True)
        turn(1.50, usage={**ok, "estimated_calls": 1}, status="cancelled")
        turn(0, usage={**ok, "unpriced_models": ["not-priced"]})
        turn(0.25, channel="website", stamp="2024-01-31T17:00:00Z")
        turn(0.000001, channel="website", tokens=0, usage={**ok, "llm_calls": 0, "embedding_tokens": 50})
        turn(100, stamp="2024-02-29T17:00:00Z")
        turn(100, stamp="2024-01-31T16:59:59Z")
        turn(100, tenant=None)
        turn(None, tokens=0, status="blocked")
        turn(0, tokens=0, usage={**ok, "llm_calls": 0})
        await db.flush()
        # A CRM widget turn plus an unrelated tenant. Preserve the original public turn.
        from sqlalchemy import text
        for table in ("chat_history", "chat_sessions", "chat_traces"):
            await db.execute(text(f"CREATE TABLE qs_crm_dev.{table} AS SELECT * FROM public.{table}"))
        await db.execute(text("UPDATE qs_crm_dev.chat_sessions SET tenant_id='qs_crm_dev' WHERE tenant_id='other'"))
        await db.execute(text("UPDATE qs_crm_dev.chat_history SET cost_usd=2 WHERE id=:id"), {"id": UUID(other)})
        return own, other, test


def test_cost_endpoints(postgres, monkeypatch):
    async def run():
        engine = create_async_engine(postgres)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        monkeypatch.setattr(session, "AsyncSessionFactory", factory)
        monkeypatch.setattr(settings, "crm_costs_test_owner", "qs_technology")
        app, keys = app_and_keys()
        reader, manager = headers(keys), headers(keys, COST_MANAGER)
        try:
            own, other, test = await seed(engine, factory)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), headers=reader,
                                         base_url="http://test"+PREFIX+"/") as client:
                assert (await client.get("balance")).json()["status"] == "unset"
                body = dict(kind="topup", event_id=str(uuid4()), amount_usd=5, effective_at="2024-02-01T00:00:00+07:00")
                assert (await client.put("balance", json=body)).status_code == 403
                async def write(**changes):
                    return await client.put("balance", headers=manager, json={**body, **changes})
                assert (await write()).status_code == 409
                initial = (await write(kind="reconcile", amount_usd=105)).json()
                assert initial["spent"]["usd"] == 102.500001
                assert initial["status"] == "low"
                monkeypatch.setattr(settings, "crm_costs_include_qs_widget", True)
                assert (await client.get("balance")).json()["spent"]["usd"] == 104.500001
                monkeypatch.setattr(settings, "crm_costs_include_qs_widget", False)
                body.update(event_id=str(uuid4()), effective_at="2024-03-02T00:00:00Z")
                for _ in range(2):
                    assert (await write()).json()["estimated_balance"]["usd"] == 7.499999
                assert (await write(amount_usd=6)).status_code == 409
                assert (await write(amount_usd=0)).status_code == 422
                assert (await client.get("balance", headers=headers(keys, tenant_id="other"))).json()["status"] == "unset"
                reset = await write(event_id=str(uuid4()), kind="reconcile", amount_usd=0,
                                    effective_at="2024-03-03T00:00:00Z")
                assert reset.json()["status"] == "depleted"
                assert reset.json()["topups"]["usd"] == 0
                budget = "budget?month=2024-02"
                assert (await client.get(budget)).json()["amount"] is None
                for _ in range(2):
                    update = await client.put(budget, json={"amount_usd": 2}, headers=manager)
                    assert update.status_code == 200 and update.json()["amount"]["usd"] == 2
                assert (await client.get(budget + "&origin=test")).json()["amount"] is None
                assert (await client.get(budget, headers=headers(keys, tenant_id="other"))).json()["amount"] is None
                summary = (await client.get("summary?month=2024-02")).json()
                assert summary["total"] == {"turns": 5, "estimated_turns": 2, "incomplete_turns": 1,
                                            "cost": {"usd": 2.750001, "vnd": 71500.03}}
                assert summary["remaining"]["usd"] == -0.750001 and summary["used_pct"] == 137.5
                assert len(summary["daily"]) == 29 and summary["daily"][0]["turns"] == 1
                assert summary["daily"][1]["turns"] == 0 and summary["daily"][-1]["turns"] == 4
                assert [x["turns"] for x in summary["channels"]] == [3, 2]
                assert summary["forecast"] is None
                history = "history?month=2024-02&limit=2"
                params, items = {}, []
                for i in range(3):
                    res = await client.get(history, params={"month": "2024-02", "limit": 2, **params})
                    assert "PRIVATE" not in res.text
                    assert res.json()["total"] == summary["total"]
                    items.extend(res.json()["items"])
                    params = {"cursor": res.json()["next_cursor"]}
                    if not i:
                        mismatch = await client.get(history + "&channel=crm&cursor=" + params["cursor"])
                        assert mismatch.json()["detail"]["code"] == "invalid_cursor"
                assert params["cursor"] is None and len({x["history_id"] for x in items}) == len(items) == 5
                assert [x["history_id"] for x in items if x["has_trace"]] == [own]
                assert items[-1]["usage"]["source"] == "estimate"
                assert (await client.get(history + "&day=29&channel=crm")).json()["total"]["turns"] == 3
                assert (await client.get(history + "&day=2")).json()["items"] == []
                assert (await client.get(history + "&origin=test")).json()["total"]["cost"]["usd"] == 4
                res = await client.get(f"history/{own}/trace")
                assert "PRIVATE" not in res.text and res.json()["steps"][0]["input_tokens"] == 30
                for uid in [other, test, uuid4()]:
                    assert (await client.get(f"history/{uid}/trace")).status_code == 404
                assert (await client.get(f"history/{test}/trace?origin=test")).status_code == 200
                assert (await client.put(budget, headers=manager, json={"amount_usd": None})).status_code == 200
                assert (await client.get(budget)).json()["amount"] is None
                monkeypatch.setenv("CRM_COSTS_REPORT_AFTER", '{"qs_technology":"2024-02-29T16:59:58Z"}')
                cutoff = type(settings)(_env_file=None).crm_costs_report_after
                assert cutoff["qs_technology"] == datetime.fromisoformat("2024-02-29T16:59:58Z")
                monkeypatch.setattr(settings, "crm_costs_report_after", cutoff)
                result = (await client.get("summary?month=2024-02")).json()
                assert [d["date"] for d in result["daily"]] == ["2024-02-29"]
                assert result["average_per_day"] == result["total"]["cost"]
                assert result["total"]["turns"] == 4
                assert (await client.get(history)).json()["total"] == result["total"]
                assert (await client.get("summary?month=2024-01")).json()["daily"] == []
                monkeypatch.setattr(settings, "crm_costs_include_qs_widget", True)
                merged = (await client.get("summary?month=2024-02")).json()
                assert merged["total"]["turns"] == 5
                assert merged["total"]["cost"]["usd"] == 4.500001
                assert (await client.get(f"history/{other}/trace")).status_code == 200
                seen, params = [], {}
                for _ in range(3):
                    page = (await client.get(history, params={"month":"2024-02", "limit":2, **params})).json()
                    assert page["total"] == merged["total"]
                    seen.extend(i["history_id"] for i in page["items"])
                    params = {"cursor": page["next_cursor"]}
                assert len(set(seen)) == 5 and other in seen
                assert (await client.get(history, headers=headers(keys, tenant_id="other"))).json()["total"]["turns"] == 1
                cutoff["qs_technology"] = datetime.fromisoformat("2024-02-29T16:59:59Z")
                assert (await client.get(history)).json()["items"] == []
                assert (await client.get(f"history/{own}/trace")).status_code == 404
                assert (await client.get(history + "&origin=test")).json()["total"]["cost"]["usd"] == 4
                assert (await client.get("balance")).json()["status"] == "depleted"
        finally:
            await engine.dispose()

    asyncio.run(run())
