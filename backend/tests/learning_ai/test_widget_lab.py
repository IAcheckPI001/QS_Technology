"""Kiểm tra cùng mã tách schema của lab Supabase trên Docker tạm."""
import asyncio
import os

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import DEFAULT_CRM_AGENT_ID, settings
from scripts.review_lab_db import SQL, postgres
from scripts.widget_lab import widget_app
from scripts.widget_supabase import TENANT, lab_engine
from tests.learning_ai.test_crm_review_postgres import widget_expert_scenario


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="opt-in disposable pgvector")
def test_crm_drafts_require_isolated_schema():
    async def scenario():
        async with postgres() as factory:
            engine = factory.kw["bind"]
            async with engine.begin() as conn:
                raw = (await conn.get_raw_connection()).driver_connection
                await raw.execute("create role anon; create role authenticated")
                await raw.execute((SQL / "crm_widget_dev.sql").read_text(encoding="utf-8"))
            isolated = lab_engine(engine, schema="qs_crm_dev", require_drafts=True)
            from sqlalchemy.exc import DBAPIError
            with pytest.raises((DBAPIError, RuntimeError)):
                async with isolated.begin():
                    pytest.fail("Must not fall through to public")
            async with engine.begin() as conn:
                raw = (await conn.get_raw_connection()).driver_connection
                for _ in range(2):
                    await raw.execute((SQL / "crm_review_drafts.sql").read_text(encoding="utf-8"))
            async with isolated.begin() as conn:
                assert await conn.scalar(text("select count(*) from crm_review_drafts")) == 0
                for role in ("anon", "authenticated"):
                    assert not await conn.scalar(text(
                        "select has_table_privilege(:role, 'qs_crm_dev.crm_review_drafts', 'SELECT')"), {"role": role})

    asyncio.run(scenario())


def test_widget_lab_checks_structured_data_without_ollama():
    from uuid import uuid4
    from app.modules.learning_ai.review.feedback import FeedbackService, ReviewError
    from unittest.mock import AsyncMock

    async def scenario():
        app, _ = widget_app(None, None, supabase=True)
        privacy = app.state.learning_privacy_pipeline
        service = FeedbackService(AsyncMock(), None, None, privacy)
        await service._check_privacy(uuid4(), ["F86 có bao nhiêu trục?"])
        for content in ("Email test@example.org", "Liên hệ 0912345678", "Giá 500 USD"):
            with pytest.raises(ReviewError) as error:
                await service._check_privacy(uuid4(), [content])
            assert error.value.code == "unsafe_knowledge"

    asyncio.run(scenario())


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="opt-in disposable pgvector")
def test_widget_lab_isolated_from_public(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_experts", {
        TENANT: {"00000000-0000-4000-8000-000000000002", DEFAULT_CRM_AGENT_ID},
    })

    async def scenario():
        async with postgres() as factory:
            engine = factory.kw["bind"]
            async with engine.begin() as conn:
                raw = (await conn.get_raw_connection()).driver_connection
                await raw.execute("create role anon; create role authenticated")
                for _ in range(2):
                    await raw.execute((SQL / "widget_lab.sql").read_text(encoding="utf-8"))
            isolated = lab_engine(engine)
            await widget_expert_scenario(async_sessionmaker(isolated, expire_on_commit=False), TENANT)
            async with engine.connect() as conn:
                for name in ("chat_sessions", "chat_history", "crm_reviews", "verified_answers"):
                    assert await conn.scalar(text(f"select count(*) from public.{name}")) == 0
                    assert await conn.scalar(text(f"select count(*) from qs_widget_lab.{name}")) > 0
                assert not await conn.scalar(text("select has_schema_privilege('anon','qs_widget_lab','usage')"))

    asyncio.run(scenario())


def test_dev_scope_cannot_target_public():
    with pytest.raises(ValueError):
        lab_engine(None, schema="public")


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="opt-in disposable pgvector")
def test_dev_review_rollback(monkeypatch):
    tenant = "qs_widget_dev"
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    # Kịch bản chung còn kiểm tra xung đột giữa hai chuyên gia trên PostgreSQL tạm.
    monkeypatch.setattr(settings, "crm_review_experts", {tenant: {"00000000-0000-4000-8000-000000000002", DEFAULT_CRM_AGENT_ID}})

    async def scenario():
        async with postgres() as factory:
            engine = factory.kw["bind"]
            async with engine.begin() as conn:
                raw = (await conn.get_raw_connection()).driver_connection
                await raw.execute("create role anon; create role authenticated")
                for _ in range(2):
                    await raw.execute((SQL / "widget_dev.sql").read_text(encoding="utf-8"))
            async with lab_engine(engine, schema=tenant).connect() as conn:
                tx = await conn.begin()
                sessions = async_sessionmaker(conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
                await widget_expert_scenario(sessions, tenant)
                assert await conn.scalar(text("select count(*) from verified_answers")) > 0
                await tx.rollback()
            async with engine.connect() as conn:
                for schema in ("public", tenant):
                    for name in ("chat_sessions", "chat_history", "crm_reviews", "verified_answers"):
                        assert await conn.scalar(text(f"select count(*) from {schema}.{name}")) == 0

    asyncio.run(scenario())
