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
