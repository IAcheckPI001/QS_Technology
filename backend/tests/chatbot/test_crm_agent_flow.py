import asyncio
from uuid import UUID

import pytest
from pydantic import SecretStr
from starlette.requests import Request

from app.modules.chatbot.agent import AgentError
from app.core.config import Settings, settings
from app.modules.chatbot.retrieval import Retriever
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from app.modules.chatbot.services.crm_widget import REVIEWER_ID, WIDGET_INTEGRATION
from app.modules.chatbot.routers.sse import stream_chat
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.services import ChatbotService
from tests.chatbot.agent_fakes import (
    FakeChunks,
    FakeEmbedder,
    ScriptedToolProvider,
    agent_runner,
    analysis_output,
    answer,
    ask,
    calls,
    chunk,
    docs_registry,
    sub_query,
    tool_messages,
)
from tests.chatbot.builders import (
    make_inbound,
    make_principal,
    make_request_context,
    make_service_principal,
)
from tests.chatbot.test_clarification import StoringHistoryRepository

SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c1")


def _send(service, text, channel=ChannelType.CRM, principal=None):
    inbound = make_inbound(text, session_id=SESSION_ID, channel=channel)
    principal = principal or (make_service_principal() if channel is ChannelType.CRM else make_principal())

    async def collect():
        return [
            chunk async for chunk in service.stream_reply(
                inbound, principal, make_request_context(channel),
            )
        ]

    return asyncio.run(collect())


def _service(provider, chunks, repository, **limits):
    runner = agent_runner(provider, docs_registry(provider, chunks), **limits)
    return ChatbotService(provider, repository, agent_runner=runner)


def test_crm_turn_runs_agent_and_records_snapshot_without_changing_state():
    provider = ScriptedToolProvider(
        turns=[calls(ask("c1", "Hướng dẫn lắp đặt F86")), answer("Lắp theo các bước [S1].")],
        analysis_outputs=[analysis_output(
            sub_query("Hướng dẫn lắp đặt F86", "guide.installation", ["F86"]),
        )],
    )
    chunks = FakeChunks({("technical_docs", ("F86",)): [chunk(1, vector=0.7), chunk(2)]})
    repository = StoringHistoryRepository()

    reply = _send(_service(provider, chunks, repository), "Hướng dẫn lắp đặt F86")

    assert reply == ["Lắp theo các bước [S1]."]
    row = repository.rows[-1]
    assert row.status == "completed"
    assert row.normalized_query == "Hướng dẫn lắp đặt F86"
    snapshot = row.retrieval_snapshot
    assert snapshot["retrieval_status"] == "ok"
    assert [task["task_id"] for task in snapshot["retrieval_tasks"]] == ["c1:task-retrieve-q1"]
    assert [c["rank"] for c in snapshot["chunks"]] == [1, 2]
    for item in snapshot["chunks"]:
        [use] = item["uses"]
        assert use["task_id"] == "c1:task-retrieve-q1"
        assert use["prompt_chars"] == len(item["content"]) and not use["truncated"]
    assert snapshot["product_models"] == ["F86"]
    assert [(s["kind"], s["name"], s["status"]) for s in snapshot["agent_steps"]] == [
        ("llm", "auto", "ok"), ("tool", "product_docs_ask", "ok"), ("llm", "auto", "ok"),
    ]
    assert row.conversation_state["mode"] == "bot"
    assert row.conversation_state["pending"] is None
    # Ngữ cảnh model được cập nhật từ lần tra cứu có nguồn (lượt sau "model đó" = F86).
    assert row.conversation_state["last_models"] == ["F86"]
    assert row.conversation_state["active_model"] == "F86"
    # Tool output (có S#) được gửi lại cho LLM ở bước sau.
    [tool_message] = tool_messages(provider.calls[1].messages)
    assert '"source_id": "S1"' in tool_message["content"]


def test_website_turn_keeps_pipeline_even_with_agent_runner():
    provider = ScriptedToolProvider(analysis_outputs=[analysis_output(
        sub_query("Địa chỉ công ty", "lookup.company_info", dependency="general"),
    )])
    repository = StoringHistoryRepository()

    reply = _send(_service(provider, FakeChunks(), repository), "Địa chỉ công ty?",
                  channel=ChannelType.WEBSITE)

    assert reply == ["pipeline answer"]
    assert provider.calls == []
    assert "agent_steps" not in repository.rows[-1].retrieval_snapshot


def test_agent_ids_from_environment(monkeypatch):
    monkeypatch.setenv("CRM_WIDGET_AGENT_IDS", '["agent-1","agent-2"]')
    assert Settings(_env_file=None).crm_widget_agent_ids == {"agent-1", "agent-2"}
    for invalid in ('"agent-1"', '[""]', '[5]', '[" agent"]'):
        monkeypatch.setenv("CRM_WIDGET_AGENT_IDS", invalid)
        with pytest.raises(ValueError):
            Settings(_env_file=None)


@pytest.mark.parametrize("employee,token,agent", [
    ("hieu", "token", False), (REVIEWER_ID, None, False), (REVIEWER_ID, "token", True),
    ("extra", None, False), ("extra", "token", False),
])
@pytest.mark.parametrize("dev", [False, True])
def test_verified_widget_scopes(monkeypatch, employee, token, agent, dev):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    question = "Hướng dẫn lắp đặt F86"
    principal = make_service_principal(integration_id=WIDGET_INTEGRATION).acting_for(
        employee, SecretStr(token) if token else None)
    monkeypatch.setattr(settings, "crm_dev_extra_agent_ids", frozenset({"extra"}))
    if dev:
        if employee == "extra":
            agent = bool(token)
        monkeypatch.setattr(settings, "crm_widget_user_id_only", True)
        monkeypatch.setattr(settings, "crm_widget_agent_ids", frozenset({REVIEWER_ID}))
        monkeypatch.setattr(settings, "crm_review_experts", {"qs_crm_dev": frozenset({"hieu"})})
        principal = principal.model_copy(update={"tenant_id": "qs_crm_dev"})
        from app.modules.learning_ai.review.feedback import FeedbackService
        assert FeedbackService.access(principal).role == ("expert" if employee == "hieu" else "staff")
    provider = ScriptedToolProvider(
        turns=[calls(ask("c1", question)), answer("agent answer [S1].")],
        analysis_outputs=[analysis_output(sub_query(question, "guide.installation", ["F86"]))])
    chunks = FakeChunks({("technical_docs", ("F86",)): [chunk(1)]})
    repository = StoringHistoryRepository()
    service = ChatbotService(provider, repository,
                             execution_stage=ExecutionStage(retriever=Retriever(FakeEmbedder(), chunks)),
                             agent_runner=agent_runner(provider, docs_registry(provider, chunks)))
    response = _send(service, question, principal=principal)
    assert response == (["agent answer [S1]."] if agent else ["pipeline answer"])
    assert bool(provider.calls) == agent
    assert chunks.calls[0]["audiences"] == (["public", "internal"] if agent and not dev else ["public"])
    assert chunks.calls[0]["verified_tenant"] == principal.tenant_id
    assert repository.rows[-1].retrieval_snapshot["public_docs_only"] == (dev or not agent)


@pytest.mark.parametrize("review,website,expected", [
    (True, True, "qs_technology"), (True, False, None), (False, True, None),
])
def test_website_reads_verified_answers_only_when_both_flags_are_on(monkeypatch, review, website, expected):
    monkeypatch.setattr(settings, "crm_review_enabled", review)
    monkeypatch.setattr(settings, "crm_review_website_enabled", website)
    question = "Hướng dẫn lắp đặt F86"
    provider = ScriptedToolProvider(analysis_outputs=[analysis_output(
        sub_query(question, "guide.installation", ["F86"]))])
    chunks = FakeChunks({("technical_docs", ("F86",)): [chunk(1)]})
    service = ChatbotService(provider, StoringHistoryRepository(),
                             execution_stage=ExecutionStage(retriever=Retriever(FakeEmbedder(), chunks)))
    principal = make_service_principal(user_id=None, integration_id="qs_website")
    assert _send(service, question, channel=ChannelType.WEBSITE, principal=principal) == ["pipeline answer"]
    # D-020: kênh website chỉ tra audience public, kể cả trong kho câu đã duyệt.
    assert chunks.calls[0]["audiences"] == ["public"]
    assert chunks.calls[0].get("verified_tenant") == expected


def test_crm_without_agent_runner_uses_pipeline_for_rollback():
    provider = ScriptedToolProvider(analysis_outputs=[analysis_output(
        sub_query("Địa chỉ công ty", "lookup.company_info", dependency="general"),
    )])
    repository = StoringHistoryRepository()

    reply = _send(ChatbotService(provider, repository), "Địa chỉ công ty?")

    assert reply == ["pipeline answer"]
    assert provider.calls == []


def test_two_turn_clarification_goes_through_history_not_pending():
    provider = ScriptedToolProvider(
        turns=[
            calls(ask("c1", "Hướng dẫn lắp đặt Astro 6A")),
            answer("Bạn đang dùng Astro 6AH hay Astro 6AV?"),
            calls(ask("c2", "Hướng dẫn lắp đặt 6AV")),
            answer("Tổng quan lắp đặt Astro 6AV [S1]."),
        ],
        analysis_outputs=[
            analysis_output(sub_query("Hướng dẫn lắp đặt Astro 6A", "guide.installation",
                                      unresolved=["Astro 6A"])),
            analysis_output(sub_query("Hướng dẫn lắp đặt 6AV", "guide.installation",
                                      ["6AV"])),
        ],
    )
    chunks = FakeChunks({("product_catalog", ("6AV",)): [chunk(7, doc_id="astro")]})
    repository = StoringHistoryRepository()
    service = _service(provider, chunks, repository)

    assert _send(service, "Hướng dẫn lắp đặt Astro 6A") == ["Bạn đang dùng Astro 6AH hay Astro 6AV?"]
    first_tool = tool_messages(provider.calls[1].messages)[0]["content"]
    assert '"status": "needs_clarification"' in first_tool and "6AV" in first_tool
    assert repository.rows[-1].conversation_state["pending"] is None

    assert _send(service, "6AV") == ["Tổng quan lắp đặt Astro 6AV [S1]."]
    second_history = [m["content"] for m in provider.calls[2].messages[1:]]
    assert second_history == [
        "Hướng dẫn lắp đặt Astro 6A", "Bạn đang dùng Astro 6AH hay Astro 6AV?", "6AV",
    ]
    assert chunks.calls[-1]["models"] == ["6AV"]


def test_agent_error_is_recorded_and_mapped_to_sse_agent_error():
    provider = ScriptedToolProvider(turns=[answer(""), answer("")])
    repository = StoringHistoryRepository()
    service = _service(provider, FakeChunks(), repository)
    request = Request({"type": "http", "method": "POST", "path": "/chat/crm",
                       "headers": [], "state": {}})
    inbound = make_inbound("Câu hỏi", session_id=SESSION_ID, channel=ChannelType.CRM)

    async def collect():
        response = stream_chat(request, service, inbound, make_service_principal(),
                               make_request_context(ChannelType.CRM))
        return [event async for event in response.body_iterator]

    events = asyncio.run(collect())

    assert events[0].startswith("event: error") and '"code": "agent_error"' in events[0]
    assert repository.rows[-1].status == "error"
    assert request.state.outcome == "agent_error"


def test_agent_error_propagates_from_service():
    provider = ScriptedToolProvider(turns=[answer(""), answer("")])

    with pytest.raises(AgentError):
        _send(_service(provider, FakeChunks(), StoringHistoryRepository()), "Câu hỏi")
