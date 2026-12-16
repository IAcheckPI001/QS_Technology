"""Lượt thử của Quản lý luồng (D-016, B3, B5): route sau cờ, ghi origin='test', giới hạn lượt thử."""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

from app.api.middleware.request_context import RequestContextMiddleware
from app.api.v1.router import build_api_router
from app.core.config import settings
from app.modules.chatbot.dependencies import (
    get_chatbot_service,
    get_session_access_service,
    get_trace_repository,
    get_turn_lease,
)
from app.modules.chatbot.routers.flow_tests import (
    FLOW_TEST_SUBJECT,
    get_flow_test_slots,
    router as flow_test_router,
)
from app.modules.chatbot.services import ChatbotService, SessionAccessService, SessionTurnLease
from app.modules.chatbot.services.flow_test_slots import FlowTestSlots
from tests.chatbot.test_chat_history import ANALYSIS_OUTPUT, FakeHistoryRepository, FakeProvider
from tests.chatbot.test_session_access import FakeSessionStore, FakeTurnLeaseStore

WEBSITE_BODY = {"message": {"text": "Địa chỉ công ty?"}}
CRM_BODY = {"user_id": "employee_456", "crm_access_token": "token-kiem-thu", "message": {"text": "Doanh số tháng này?"}}


class Harness:
    def __init__(self, slots: FlowTestSlots | None = None):
        self.history = FakeHistoryRepository()
        self.sessions = FakeSessionStore()
        self.leases = FakeTurnLeaseStore()
        self.slots = slots or FlowTestSlots(max_total=2, max_per_tester=1)
        self.seen = []
        app = FastAPI()
        app.include_router(flow_test_router)
        app.dependency_overrides[get_session_access_service] = lambda: SessionAccessService(self.sessions)
        app.dependency_overrides[get_turn_lease] = lambda: SessionTurnLease(self.leases, ttl_s=120)
        app.dependency_overrides[get_trace_repository] = lambda: None
        app.dependency_overrides[get_flow_test_slots] = lambda: self.slots

        harness = self

        class RecordingService(ChatbotService):
            async def stream_reply(self, inbound, principal, request_context):
                harness.seen.append((inbound, principal, request_context))
                async for chunk in super().stream_reply(inbound, principal, request_context):
                    yield chunk

        app.dependency_overrides[get_chatbot_service] = lambda: RecordingService(FakeProvider(["Xin ", "chào"]), self.history)
        self.client = TestClient(RequestContextMiddleware(app))


def _events(text: str) -> list[str]:
    return [line.removeprefix("event: ") for line in text.splitlines() if line.startswith("event: ")]


def test_routes_are_mounted_only_when_flag_is_on():
    def paths(config):
        app = FastAPI()
        app.include_router(build_api_router(config))
        return set(app.openapi()["paths"])

    assert settings.model_fields["flow_test_enabled"].default is False
    assert "/workspace/flow-tests/website" not in paths(settings.model_copy(update={"flow_test_enabled": False}))
    on = paths(settings.model_copy(update={"flow_test_enabled": True}))
    assert {"/workspace/flow-tests/website", "/workspace/flow-tests/crm"} <= on
    # Route chat thật luôn có, không phụ thuộc cờ.
    assert "/chat/website" in on and "/chat/crm" in on


def test_website_test_turn_runs_real_service_and_records_origin_test():
    harness = Harness()
    response = harness.client.post("/workspace/flow-tests/website", json=WEBSITE_BODY, headers={"X-Flow-Tester": "a@qs"})

    assert response.status_code == 200
    assert "done" in _events(response.text)
    _, principal, context = harness.seen[0]
    assert context.origin == "test"
    assert principal.subject_id == FLOW_TEST_SUBJECT and principal.authn_method == "workspace_flow_test"
    assert harness.history.created[-1]["origin"] == "test"
    assert harness.history.created[-1]["status"] == "completed"
    assert harness.slots.in_use == 0  # nhả chỗ khi stream xong


def _span_events(text: str) -> list[dict]:
    events, name = [], None
    for line in text.splitlines():
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: ") and name == "span":
            events.append(json.loads(line.removeprefix("data: ")))
    return events


@pytest.mark.parametrize("enabled", [False, True])
def test_tokenizer_warmup_before_serving(monkeypatch, enabled):
    from app import main

    calls = []
    config = settings.model_copy(update={
        "openai_api_key": "test", "openai_model": "gpt-6-luna", "crm_chat_flow": "pipeline",
        "chat_tokenizer_warmup": enabled, "flow_test_enabled": False,
        "chat_sources_enabled": False, "learning_api_enabled": False,
    })
    monkeypatch.setattr(main, "settings", config)
    monkeypatch.setattr(main, "count_tokens", lambda text, model: calls.append((text, model)))
    monkeypatch.setattr(main, "load_technical_coverage", AsyncMock())
    with TestClient(FastAPI(lifespan=main.lifespan)):
        assert calls == ([("QS", "gpt-6-luna")] if enabled else [])


@pytest.mark.parametrize(("analysis_effort", "answer_effort", "prompt"), [
    ("low", "medium", "v1"),
    ("baseline", "baseline", "v1"),
    ("medium", "baseline", "baseline"),
    ("baseline", "none", "baseline"),
])
def test_website_test_overrides_are_isolated_per_stage_and_route(monkeypatch, analysis_effort, answer_effort, prompt):
    from app import main
    from app.modules.chatbot import dependencies
    from app.modules.chatbot.providers import openai as provider_module
    from tests.chatbot.builders import make_principal

    config = settings.model_copy(update={
        "openai_api_key": "test", "openai_model": "gpt-4o-mini", "crm_chat_flow": "pipeline",
        "flow_test_enabled": True, "flow_test_website_analysis_effort": analysis_effort,
        "flow_test_website_answer_effort": answer_effort, "flow_test_website_answer_prompt": prompt,
        "chat_sources_enabled": False, "supabase_url": "", "supabase_service_role_key": "",
        "learning_api_enabled": False,
    })
    monkeypatch.setattr(main, "settings", config)
    monkeypatch.setattr(main, "load_technical_coverage", AsyncMock())
    monkeypatch.setattr(main, "build_retriever", lambda *_: None)

    sent = []

    def event_stream(*events):
        return httpx.Response(200, headers={"content-type": "text/event-stream"},
                              text="".join(f"data: {json.dumps(event)}\n\n" for event in events))

    def handle(request):
        path, payload = request.url.path, json.loads(request.content)
        sent.append((path, payload))
        stream = payload.get("stream", False)
        content = "Kiểm thử" if stream else json.dumps(ANALYSIS_OUTPUT)
        if path == "/v1/responses":
            response = {
                "id": "resp_test", "object": "response", "created_at": 1,
                "model": payload["model"], "status": "completed",
                "output": [{"type": "message", "role": "assistant", "id": "msg_test", "status": "completed",
                            "content": [{"type": "output_text", "text": content, "annotations": []}]}],
            }
            if stream:
                return event_stream(
                    {"type": "response.output_text.delta", "item_id": "msg_test", "delta": content,
                     "output_index": 0, "content_index": 0, "sequence_number": 1, "logprobs": []},
                    {"type": "response.completed", "sequence_number": 2, "response": response},
                )
            return httpx.Response(200, json=response)
        assert path == "/v1/chat/completions"
        reply = {"role": "assistant", "content": content}
        response = {
            "id": "chat_test", "created": 1, "model": payload["model"],
            "object": "chat.completion.chunk" if stream else "chat.completion",
            "choices": [{"index": 0, "finish_reason": "stop", ("delta" if stream else "message"): reply}],
        }
        return event_stream(response) if stream else httpx.Response(200, json=response)

    monkeypatch.setattr(provider_module, "AsyncOpenAI", lambda **options: AsyncOpenAI(
        **options, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)),
    ))
    harness = Harness()
    app = FastAPI(lifespan=main.lifespan)
    app.include_router(build_api_router(config))
    app.dependency_overrides.update(harness.client.app.app.dependency_overrides)
    app.dependency_overrides.pop(get_chatbot_service)
    app.dependency_overrides[dependencies.get_turn_history] = lambda: harness.history
    app.dependency_overrides[dependencies.get_website_principal] = make_principal

    with TestClient(RequestContextMiddleware(app)) as client:
        for path, body, efforts, expected_prompt in (
            ("/workspace/flow-tests/website", WEBSITE_BODY, (analysis_effort, answer_effort), prompt),
            ("/chat/website", WEBSITE_BODY, ("baseline", "baseline"), "baseline"),
            ("/workspace/flow-tests/crm", CRM_BODY, ("baseline", "baseline"), "baseline"),
        ):
            sent.clear()
            reply = client.post(path, json=body)
            assert reply.status_code == 200 and "done" in _events(reply.text)
            assert "Kiểm thử" in reply.text
            assert len(sent) == 2
            for (api, payload), effort in zip(sent, efforts, strict=True):
                if effort == "baseline":
                    assert api == "/v1/chat/completions" and payload["model"] == "gpt-4o-mini"
                    assert "reasoning_effort" not in payload
                else:
                    assert api == "/v1/responses" and payload["model"] == "gpt-6-luna"
                    assert payload["reasoning"] == {"effort": effort}
            if analysis_effort != "baseline" and path == "/workspace/flow-tests/website":
                assert sent[0][1]["text"]["format"]["strict"] is True
            assert ("<evidence_rules>" in json.dumps(sent[1][1])) == (expected_prompt == "v1")
            assert harness.history.created[-1]["model"] == sent[1][1]["model"]


def test_test_turn_streams_span_events_in_pairs_without_message_content():
    harness = Harness()
    response = harness.client.post("/workspace/flow-tests/website", json=WEBSITE_BODY)

    spans = _span_events(response.text)
    names = [event["name"] for event in spans]
    assert "stage.security" in names and "stage.analysis" in names and "history.write" in names
    starts = {event["span_id"] for event in spans if event["phase"] == "start"}
    ends = {event["span_id"]: event for event in spans if event["phase"] == "end"}
    assert starts == set(ends)  # mỗi span mở đều có đóng
    assert all(event["status"] and event["duration_ms"] is not None for event in ends.values())
    assert all("status" not in event for event in spans if event["phase"] == "start")
    # Chỉ metadata: không có câu hỏi hay câu trả lời trong event.
    assert "Địa chỉ công ty" not in response.text.split("event: delta")[0]
    assert all("Xin" not in str(event) for event in spans)
    # span đến trước done
    assert response.text.index("event: span") < response.text.index("event: done")


def test_live_website_route_never_emits_span_events():
    from app.modules.chatbot.dependencies import get_website_principal
    from app.modules.chatbot.routers import router as chat_router
    from tests.chatbot.builders import make_principal

    harness = Harness()
    app = FastAPI()
    app.include_router(chat_router)
    app.dependency_overrides.update(harness.client.app.app.dependency_overrides)
    app.dependency_overrides[get_website_principal] = make_principal
    response = TestClient(RequestContextMiddleware(app)).post("/chat/website", json=WEBSITE_BODY)

    assert response.status_code == 200
    events = set(_events(response.text))
    assert "span" not in events
    assert events <= {"status", "delta", "sources", "done"}
    assert harness.history.created[-1]["origin"] == "live"


def test_span_emitter_skips_detached_spans_and_closes_with_status():
    from app.core.tracing import Span
    from app.modules.chatbot.services.span_events import SpanEmitter

    seen = []
    emitter = SpanEmitter(seen.append)
    emitter("start", Span(span_id="", parent_id=None, name="detached", kind="internal", start_ms=0.0))
    opened = Span(span_id="0002", parent_id="0001", name="stage.analysis", kind="stage", start_ms=12.34, attributes={"routes": ["retrieve"]})
    emitter("start", opened)
    opened.duration_ms, opened.status = 50.06, "error"
    emitter("end", opened)
    assert [event["phase"] for event in seen] == ["start", "end"]
    assert seen[1] == {
        "phase": "end", "span_id": "0002", "parent_id": "0001", "name": "stage.analysis", "kind": "stage",
        "start_ms": 12.3, "attributes": {"routes": ["retrieve"]}, "duration_ms": 50.1, "status": "error",
    }


def test_crm_test_turn_acts_for_user_with_token_from_request():
    harness = Harness()
    response = harness.client.post("/workspace/flow-tests/crm", json=CRM_BODY)

    assert response.status_code == 200
    _, principal, context = harness.seen[0]
    assert context.origin == "test" and context.channel.value == "crm"
    assert principal.acting_user_id == "employee_456"
    assert principal.crm_access_token.get_secret_value() == "token-kiem-thu"
    assert "token-kiem-thu" not in repr(principal)


def test_busy_slots_return_429_without_running_a_turn():
    slots = FlowTestSlots(max_total=2, max_per_tester=1)
    held = slots.try_acquire("a@qs")
    harness = Harness(slots)

    same_tester = harness.client.post("/workspace/flow-tests/website", json=WEBSITE_BODY, headers={"X-Flow-Tester": "a@qs"})
    assert same_tester.status_code == 429
    assert same_tester.json()["detail"]["code"] == "flow_test_busy"
    assert harness.seen == []

    other = harness.client.post("/workspace/flow-tests/website", json=WEBSITE_BODY, headers={"X-Flow-Tester": "b@qs"})
    assert other.status_code == 200
    slots.release(held)


def test_errors_before_stream_release_the_slot():
    harness = Harness()
    response = harness.client.post(
        "/workspace/flow-tests/website",
        json={**WEBSITE_BODY, "session_id": "00000000-0000-0000-0000-00000000dead"},
    )
    assert response.status_code == 404  # phiên không tồn tại: lỗi trước khi stream
    assert harness.slots.in_use == 0


def test_slots_limit_total_and_per_tester_and_expire():
    now = [0.0]
    slots = FlowTestSlots(max_total=2, max_per_tester=1, ttl_s=10, clock=lambda: now[0])
    first = slots.try_acquire("a")
    assert first is not None
    assert slots.try_acquire("a") is None  # mỗi người một lượt
    second = slots.try_acquire("b")
    assert slots.try_acquire("c") is None  # đủ tổng
    slots.release(second)
    assert slots.try_acquire("c") is not None
    now[0] = 11.0  # chỗ bị bỏ quá hạn được thu hồi
    assert slots.try_acquire("a") is not None
