import asyncio
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api.middleware.request_context import RequestContextMiddleware
from app.api.v1.router import build_api_router
from app.core.config import Settings, settings
from app.modules.chatbot.dependencies import get_service_auth_service
from app.modules.chatbot.repositories.cost_repository import CostRepository, CostScope
from app.modules.chatbot.schemas.security.principal import COST_MANAGER, COST_READER
from app.modules.chatbot.services.conversation_filters import VN_TZ
from app.modules.chatbot.services.cost_report import CostReport
from app.modules.chatbot.services.service_auth import ServiceAuthService
from tests.chatbot.test_chat_routes import CRM_BODY, FakeServiceKeyStore

PREFIX = "/chatbot/costs"


def test_invalid_rate_rejected_when_enabled():
    with pytest.raises(ValueError, match="USD_TO_VND_RATE"):
        Settings(CRM_COSTS_API_ENABLED=True, USD_TO_VND_RATE=0)


def app_and_keys():
    app = FastAPI()
    app.include_router(build_api_router(settings.model_copy(update={"crm_costs_api_enabled": True})))
    keys = FakeServiceKeyStore()
    app.dependency_overrides[get_service_auth_service] = lambda: ServiceAuthService(keys)
    return app, keys


def headers(keys, integration=COST_READER, **kw):
    return {"Authorization": "Bearer " + keys.issue(integration_id=integration, **kw)}


def test_cost_routes_and_auth(monkeypatch):
    off = FastAPI()
    off.include_router(build_api_router(settings.model_copy(update={"crm_costs_api_enabled": False})))
    assert not any(p.startswith(PREFIX) for p in off.openapi()["paths"])
    app, keys = app_and_keys()
    assert app.openapi()["paths"][PREFIX + "/summary"]["get"]["security"] == [{"CostKey": []}]
    client = TestClient(RequestContextMiddleware(app))
    url = PREFIX + "/summary?month=2024-02"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=headers(keys, "crm_sales")).status_code == 403
    assert client.get(url, headers=headers(keys, channel="website")).status_code == 403
    reader = headers(keys)
    assert client.post("/chat/crm", json=CRM_BODY, headers=reader).status_code == 403
    assert client.put(PREFIX + "/budget?month=2024-02", headers=reader, json={"amount_usd": 1}).status_code == 403
    assert client.get(url + "&origin=test", headers=reader).status_code == 403
    assert client.get(url + "&origin=all", headers=reader).status_code == 422
    assert client.get(PREFIX + "/summary?month=2024-13", headers=reader).status_code == 422
    for query in ("day=30", "channel=other", "cursor=***", "limit=0", "limit=101"):
        response = client.get(PREFIX + "/history?month=2024-02&" + query, headers=reader)
        assert response.status_code == 422
        assert response.json()["detail"]["request_id"] == response.headers["x-request-id"]
    for value in [0, -5, True, 1.234, 10**10, "nan"]:
        response = client.put(PREFIX + "/budget?month=2024-02", headers=headers(keys, COST_MANAGER),
                              json={"amount_usd": value})
        assert response.status_code == 422, value
    monkeypatch.setattr(CostRepository, "breakdown", AsyncMock(side_effect=SQLAlchemyError()))
    assert client.get(url, headers=reader).status_code == 503
    keys.fail = True
    assert client.get(url, headers=reader).status_code == 503


def test_forecast_full_days_empty_missing_budget_and_incomplete():
    repo = AsyncMock()
    now = datetime(2026, 12, 4, 9, tzinfo=VN_TZ)
    report = CostReport(repo, CostScope("qs_technology", "live"), 26000, now)
    repo.budget.return_value = None
    repo.breakdown.return_value = []
    empty = asyncio.run(report.summary("2026-12"))
    assert len(empty.daily) == 4 and empty.total.turns == 0
    assert empty.forecast is empty.used_pct is empty.remaining is empty.average_per_turn is None
    assert empty.channels[0].share_pct is None
    repo.budget.return_value = SimpleNamespace(amount_usd=Decimal("20.00"), updated_at=now)
    repo.breakdown.return_value = [
        SimpleNamespace(day=date(2026, 12, i), channel="crm", turns=1, usd=Decimal(v),
                        estimated_turns=0, incomplete_turns=0) for i, v in [(1, "3"), (4, "2.5")]
    ]
    result = asyncio.run(report.summary("2026-12"))
    assert result.total.cost.vnd == 143000
    assert result.forecast.usd == 31 and result.forecast_remaining.usd == -11
    assert result.used_pct == 27.5 and result.remaining.usd == 14.5
    repo.breakdown.return_value[0].incomplete_turns = 1
    assert asyncio.run(report.summary("2026-12")).forecast is None


def test_trace_allowlist_and_absence(monkeypatch):
    app, keys = app_and_keys()
    client = TestClient(app)
    uid = uuid4()
    row = SimpleNamespace(session_id=uuid4(), channel="crm", duration_ms=10, trace={
        "summary": {"dropped_spans": 3},
        "spans": [
            {"kind": "tool", "attributes": {"input": "PRIVATE"}},
            {"kind": "llm", "status": "ok", "attributes": {"input_tokens": 13, "tool_calls": ["PRIVATE"]}},
            {"kind": "embedding", "status": "cancelled", "attributes": {"usage_estimated": True}},
        ],
    })
    monkeypatch.setattr(CostRepository, "trace", AsyncMock(side_effect=[row, None]))
    url = PREFIX + f"/history/{uid}/trace"
    response = client.get(url, headers=headers(keys))
    assert "PRIVATE" not in response.text
    trace = response.json()
    assert trace["dropped_spans"] == 3 and len(trace["steps"]) == 2
    assert trace["steps"][1]["estimated"] and trace["steps"][1]["input_tokens"] is None
    assert client.get(url, headers=headers(keys)).status_code == 404
