"""Nút chọn khi bot hỏi lại: event SSE `choice`, `message.choice_ref` (cờ CHAT_CHOICE_EVENTS_ENABLED).

Thiết kế: docs/ai/reports/chat_choice_event_design_2026-12-04.md.
"""

import asyncio
import json
from types import SimpleNamespace
from uuid import UUID, uuid4

from starlette.requests import Request

from app.core.config import Settings
from app.modules.chatbot.agent.prompts import render_session_state
from app.modules.chatbot.clarification.choice import (
    choice_matches_answer,
    resolve_choice_ref,
    turn_choice_out,
    waiting_choice,
    website_options,
)
from app.modules.chatbot.clarification.state_update import merge_facts
from app.modules.chatbot.routers.sse import stream_chat
from app.modules.chatbot.schemas.channels import CRMChatIn, WebsiteChatIn
from app.modules.chatbot.schemas.choice import ChoiceRef
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import (
    ChoiceOption,
    ConversationState,
    PendingChoice,
    PendingClarification,
    SessionFacts,
    ToolMemory,
)
from app.modules.chatbot.services import ChatbotService
from app.modules.chatbot.services.turn_sources import turn_choice_info
from tests.chatbot.agent_fakes import (
    FakeChunks,
    ScriptedToolProvider,
    agent_runner,
    analysis_output,
    answer,
    ask,
    calls,
    chunk,
    docs_registry,
    sub_query,
)
from tests.chatbot.builders import make_inbound, make_principal, make_request_context, make_service_principal
from tests.chatbot.test_clarification import F84_RAW, AnalysisProvider, StoringHistoryRepository

SESSION_ID = UUID("00000000-0000-0000-0000-0000000000e1")
ASKED_ID = "11111111-1111-1111-1111-111111111111"
OTHER_ID = "22222222-2222-2222-2222-222222222222"


def _options(*keys: str) -> list[ChoiceOption]:
    return [ChoiceOption(n=n, label=f"Astro {key}", key=key) for n, key in enumerate(keys, start=1)]


def _pending_choice(*keys: str, asked: str | None = ASKED_ID, attempts: int = 1) -> PendingChoice:
    return PendingChoice(kind="model", source_tool="product_docs_ask", options=_options(*keys),
                         attempts=attempts, asked_history_id=asked)


def _website_pending(candidates, *, blocking=True, asked: str | None = ASKED_ID) -> PendingClarification:
    return PendingClarification(
        focus="F84", question_type="confirm" if len(candidates) == 1 else "choose", candidates=list(candidates),
        llm_raw={"sub_queries": list(F84_RAW), "mentions": ["F84"], "reason": "x"}, ttl=2, blocking=blocking,
        asked_history_id=asked,
    )


# --- schema gửi lên ---------------------------------------------------------------


def test_choice_ref_is_optional_and_malformed_ref_is_dropped_not_rejected():
    plain = WebsiteChatIn.model_validate({"message": {"text": "F86"}})
    assert plain.message.choice_ref is None
    ok = WebsiteChatIn.model_validate({"message": {"text": "Astro 6AV", "choice_ref": {"choice_id": ASKED_ID, "key": "6AV"}}})
    assert ok.message.choice_ref == ChoiceRef(choice_id=UUID(ASKED_ID), key="6AV")
    for bad in ({"choice_id": "không-phải-uuid", "key": "6AV"}, {"choice_id": ASKED_ID}, {"choice_id": ASKED_ID,
                "key": "x" * 129}, "6AV"):
        parsed = WebsiteChatIn.model_validate({"message": {"text": "Astro 6AV", "choice_ref": bad}})
        assert parsed.message.text == "Astro 6AV" and parsed.message.choice_ref is None
    crm = CRMChatIn.model_validate({"user_id": "u1", "message": {"text": "x", "choice_ref": {"choice_id": ASKED_ID,
                                                                                             "key": "k"}}})
    assert crm.message.choice_ref is not None


def test_flag_defaults_off():
    assert Settings(_env_file=None).chat_choice_events_enabled is False


# --- kiểm choice_ref ---------------------------------------------------------------


def test_resolve_choice_ref_statuses():
    options = _options("6AV", "6AH")
    ref = ChoiceRef(choice_id=UUID(ASKED_ID), key="6AH")
    assert resolve_choice_ref(None, enabled=True, asked_history_id=ASKED_ID, options=options).status == "absent"
    assert resolve_choice_ref(ref, enabled=False, asked_history_id=ASKED_ID, options=options).status == "disabled"
    assert resolve_choice_ref(ref, enabled=True, asked_history_id=OTHER_ID, options=options).status == "stale"
    assert resolve_choice_ref(ref, enabled=True, asked_history_id=None, options=options).status == "stale"
    assert resolve_choice_ref(ref, enabled=True, asked_history_id=ASKED_ID, options=[]).status == "stale"
    unknown = ChoiceRef(choice_id=UUID(ASKED_ID), key="6AVE")
    assert resolve_choice_ref(unknown, enabled=True, asked_history_id=ASKED_ID, options=options).status == "unknown_key"
    accepted = resolve_choice_ref(ref, enabled=True, asked_history_id=ASKED_ID, options=options)
    assert accepted.status == "accepted" and accepted.option == options[1]


def test_waiting_choice_reads_channel_state_and_respects_owner():
    facts = SessionFacts(owner="staff-1", pending_choice=_pending_choice("6AV", "6AH"))
    conversation = ConversationState(facts=facts, pending=_website_pending(["F86", "6AV"]))
    asked, options = waiting_choice(conversation, agent=True, owner="staff-1")
    assert asked == ASKED_ID and [item.key for item in options] == ["6AV", "6AH"]
    assert waiting_choice(conversation, agent=True, owner="staff-2") == (None, [])      # đổi nhân viên
    asked, options = waiting_choice(conversation, agent=False, owner=None)
    assert asked == ASKED_ID and [item.key for item in options] == ["F86", "6AV"]
    assert waiting_choice(ConversationState(), agent=False, owner=None) == (None, [])


def test_website_options_use_display_names_and_skip_open_questions():
    options = website_options(_website_pending(["6AH", "F86"]))
    assert [(item.n, item.key) for item in options] == [(1, "6AH"), (2, "F86")]
    assert "6AH" in options[0].label
    open_pending = _website_pending([]).model_copy(update={"question_type": "open"})
    assert website_options(open_pending) == [] and website_options(None) == []


# --- dựng event --------------------------------------------------------------------


def test_choice_matches_answer_requires_two_listed_options():
    options = _options("6AV", "6AH", "6AVE")
    assert choice_matches_answer(options, "Bạn dùng Astro 6AV hay Astro 6AH?")
    assert choice_matches_answer(options, "Chọn 1. 6av  2. 6ah")                     # không phân biệt hoa thường
    assert not choice_matches_answer(options, "Tôi đoán bạn dùng Astro 6AV, đây là hướng dẫn.")
    assert not choice_matches_answer(options, "Bạn dùng model nào?")
    assert choice_matches_answer(_options("6AV"), "Có phải Astro 6AV không?")


def test_turn_choice_out_only_for_question_asked_this_turn():
    facts = SessionFacts(pending_choice=_pending_choice("6AV", "6AH"))
    choice, suppressed = turn_choice_out(ConversationState(facts=facts), agent=True, history_id=ASKED_ID,
                                         answer="Astro 6AV hay Astro 6AH?")
    assert not suppressed and choice is not None
    assert (choice.source, choice.kind, choice.question_type, str(choice.choice_id)) == (
        "crm_agent", "model", "choose", ASKED_ID)
    assert [(item.n, item.key) for item in choice.options] == [(1, "6AV"), (2, "6AH")]
    # Lựa chọn của lượt trước còn trong state: không gửi lại.
    assert turn_choice_out(ConversationState(facts=facts), agent=True, history_id=OTHER_ID,
                           answer="Astro 6AV hay Astro 6AH?") == (None, False)
    # LLM không liệt kê các lựa chọn: không gửi, báo suppressed.
    assert turn_choice_out(ConversationState(facts=facts), agent=True, history_id=ASKED_ID,
                           answer="Bạn dùng model nào?") == (None, True)


def test_turn_choice_out_website_rules():
    blocking = ConversationState(pending=_website_pending(["F86"]))
    choice, _ = turn_choice_out(blocking, agent=False, history_id=ASKED_ID, answer="")
    assert choice is not None and choice.question_type == "confirm" and choice.source == "website_qa"
    # Câu hỏi model ở cuối câu trả lời chung (không chặn): chỉ gợi ý khi có ≥ 2 ứng viên.
    one = ConversationState(pending=_website_pending(["F86"], blocking=False))
    assert turn_choice_out(one, agent=False, history_id=ASKED_ID, answer="") == (None, False)
    two = ConversationState(pending=_website_pending(["F86", "6AV"], blocking=False))
    assert turn_choice_out(two, agent=False, history_id=ASKED_ID, answer="")[0] is not None
    kept = ConversationState(pending=_website_pending(["F86"], asked=OTHER_ID))
    assert turn_choice_out(kept, agent=False, history_id=ASKED_ID, answer="") == (None, False)


def test_turn_choice_info_reads_snapshot_and_tolerates_bad_data():
    facts = SessionFacts(pending_choice=_pending_choice("6AV", "6AH"))
    choice, _ = turn_choice_out(ConversationState(facts=facts), agent=True, history_id=ASKED_ID,
                                answer="Astro 6AV hay Astro 6AH?")
    assert turn_choice_info({"choice": choice.model_dump(mode="json")}) == choice
    assert turn_choice_info({}) is None and turn_choice_info(None) is None
    assert turn_choice_info({"choice": {"kind": "model"}}) is None


# --- crm-agent: session_state và facts ---------------------------------------------


def test_session_state_shows_chosen_option_instead_of_list():
    facts = SessionFacts(pending_reason="ambiguous", pending_choice=_pending_choice("6AV", "6AH"))
    chosen = facts.pending_choice.options[1]
    text = render_session_state(facts, len, budget=10_000, chosen=chosen)
    assert "đã bấm chọn phương án 2" in text and "(mã 6AH)" in text and "product_docs_ask" in text
    assert "1. " not in text                                                   # không còn danh sách để đoán
    assert "1. " in render_session_state(facts, len, budget=10_000)


def test_merge_facts_records_history_id_and_chosen_turn_restarts_attempts():
    choice = PendingChoice(kind="model", source_tool="product_docs_ask", options=_options("6AV", "6AH"))
    memory = [ToolMemory(choice=choice)]
    previous = SessionFacts(pending_choice=_pending_choice("6AV", "6AH", attempts=1))
    asked = merge_facts(previous, memory, None, "ambiguous", history_id=OTHER_ID)
    assert asked.pending_choice.asked_history_id == OTHER_ID and asked.pending_choice.attempts == 2
    chosen = merge_facts(previous, memory, None, "ambiguous", history_id=OTHER_ID, chosen=True)
    assert chosen.pending_choice.attempts == 1
    assert merge_facts(previous, [], None, "answered", history_id=OTHER_ID).pending_choice is None


# --- end-to-end qua service và SSE -------------------------------------------------


def _agent_service(provider, chunks, repository, *, choice_events=True) -> ChatbotService:
    runner = agent_runner(provider, docs_registry(provider, chunks))
    return ChatbotService(provider, repository, agent_runner=runner, choice_events=choice_events)


def _events(service, text, *, channel=ChannelType.CRM, message_id=None, choice_ref=None) -> list[str]:
    path = "/chat/crm" if channel is ChannelType.CRM else "/chat/website"
    request = Request({"type": "http", "method": "POST", "path": path, "headers": [], "state": {}})
    inbound = make_inbound(text, session_id=SESSION_ID, channel=channel, message_id=message_id or str(uuid4()))
    inbound.message.choice_ref = choice_ref
    principal = make_service_principal() if channel is ChannelType.CRM else make_principal()

    async def collect():
        response = stream_chat(request, service, inbound, principal, make_request_context(channel))
        return [event async for event in response.body_iterator]

    return asyncio.run(collect())


def _names(events: list[str]) -> list[str]:
    return [event.split("\n", 1)[0].removeprefix("event: ") for event in events]


def _payload(events: list[str], name: str) -> dict:
    event = next(item for item in events if item.startswith(f"event: {name}\n"))
    return json.loads(event.split("data: ", 1)[1])


def _astro_provider(second_answer="Tổng quan lắp đặt Astro 6AV [S1].", first_answer="Bạn dùng Astro 6AH hay Astro 6AV?"):
    return ScriptedToolProvider(
        turns=[
            calls(ask("c1", "Hướng dẫn lắp đặt Astro 6A")),
            answer(first_answer),
            calls(ask("c2", "Hướng dẫn lắp đặt 6AV")),
            answer(second_answer),
        ],
        analysis_outputs=[
            analysis_output(sub_query("Hướng dẫn lắp đặt Astro 6A", "guide.installation", unresolved=["Astro 6A"])),
            analysis_output(sub_query("Hướng dẫn lắp đặt 6AV", "guide.installation", ["6AV"])),
        ],
    )


def test_agent_turn_emits_choice_then_chosen_option_reaches_session_state():
    provider = _astro_provider()
    chunks = FakeChunks({("product_catalog", ("6AV",)): [chunk(7, doc_id="astro")]})
    repository = StoringHistoryRepository()
    service = _agent_service(provider, chunks, repository)

    events = _events(service, "Hướng dẫn lắp đặt Astro 6A", message_id=ASKED_ID)
    assert _names(events) == ["delta", "choice", "done"]
    choice = _payload(events, "choice")
    assert choice["choice_id"] == ASKED_ID and choice["source"] == "crm_agent" and choice["allow_free_text"] is True
    keys = [item["key"] for item in choice["options"]]
    assert "6AV" in keys and "6AH" in keys
    assert repository.rows[-1].retrieval_snapshot["choice"] == choice              # GET /history dựng lại được
    assert repository.rows[-1].conversation_state["facts"]["pending_choice"]["asked_history_id"] == ASKED_ID

    option = next(item for item in choice["options"] if item["key"] == "6AV")
    events = _events(service, option["label"], choice_ref=ChoiceRef(choice_id=UUID(ASKED_ID), key="6AV"))
    assert _names(events) == ["delta", "done"]
    system = provider.calls[2].messages[0]["content"]
    assert f"đã bấm chọn phương án {option['n']}" in system and "(mã 6AV)" in system
    assert repository.rows[-1].conversation_state["facts"]["pending_choice"] is None
    assert "choice" not in repository.rows[-1].retrieval_snapshot


def test_agent_choice_suppressed_when_answer_does_not_list_options():
    provider = _astro_provider(first_answer="Bạn đang dùng model nào?")
    repository = StoringHistoryRepository()
    events = _events(_agent_service(provider, FakeChunks(), repository), "Hướng dẫn lắp đặt Astro 6A",
                     message_id=ASKED_ID)
    assert _names(events) == ["delta", "done"]
    assert repository.rows[-1].conversation_state["facts"]["pending_choice"] is not None    # LC-20 vẫn lưu


def test_agent_flag_off_keeps_old_events_and_ignores_choice_ref():
    provider = _astro_provider()
    chunks = FakeChunks({("product_catalog", ("6AV",)): [chunk(7, doc_id="astro")]})
    service = _agent_service(provider, chunks, StoringHistoryRepository(), choice_events=False)
    assert _names(_events(service, "Hướng dẫn lắp đặt Astro 6A", message_id=ASKED_ID)) == ["delta", "done"]
    _events(service, "Astro 6AV", choice_ref=ChoiceRef(choice_id=UUID(ASKED_ID), key="6AV"))
    assert "đã bấm chọn" not in provider.calls[2].messages[0]["content"]


def test_website_blocking_question_emits_confirm_choice():
    provider = AnalysisProvider([{"sub_queries": F84_RAW, "pending_answer": None}])
    repository = StoringHistoryRepository()
    service = ChatbotService(provider, repository, choice_events=True)
    events = _events(service, "F84 khác gì với F54, và nó hoạt động như nào?", channel=ChannelType.WEBSITE,
                     message_id=ASKED_ID)
    assert _names(events)[-2:] == ["choice", "done"]
    choice = _payload(events, "choice")
    assert (choice["source"], choice["kind"], choice["question_type"]) == ("website_qa", "model", "confirm")
    assert [item["key"] for item in choice["options"]] == ["F86"]
    assert repository.rows[-1].conversation_state["pending"]["asked_history_id"] == ASKED_ID


def _seeded_website(pending: PendingClarification, outputs=(), choice_events=True):
    state = ConversationState(pending=pending, clarify_attempts=1)
    repository = StoringHistoryRepository([SimpleNamespace(
        id=ASKED_ID, status="completed", query_origin="F84 khác gì với F54", answer="Bạn dùng model nào?",
        conversation_state=state.model_dump(mode="json"),
    )])
    provider = AnalysisProvider(list(outputs))
    return provider, repository, ChatbotService(provider, repository, choice_events=choice_events)


CHITCHAT = {"sub_queries": [{**F84_RAW[0], "intent": "other.chitchat", "product_models": [],
                             "unresolved_mentions": []}], "pending_answer": None}
FIVE = ["F86", "6AV", "6AH", "6AVE", "6AHE"]


def test_website_choice_ref_resumes_with_fifth_option_without_llm():
    provider, repository, service = _seeded_website(_website_pending(FIVE))
    _events(service, "cái cuối", channel=ChannelType.WEBSITE,
            choice_ref=ChoiceRef(choice_id=UUID(ASKED_ID), key="6AHE"))
    assert provider.analysis_calls == 0                                         # không qua matcher hay LLM
    state = repository.rows[-1].conversation_state
    assert state["pending"] is None and "6AHE" in state["last_models"]


def test_website_stale_or_disabled_choice_ref_falls_back_to_text():
    for pending, enabled in ((_website_pending(FIVE, asked=OTHER_ID), True), (_website_pending(FIVE), False)):
        provider, _, service = _seeded_website(pending, outputs=[CHITCHAT], choice_events=enabled)
        _events(service, "cái cuối", channel=ChannelType.WEBSITE,
                choice_ref=ChoiceRef(choice_id=UUID(ASKED_ID), key="6AHE"))
        assert provider.analysis_calls == 1                                     # đường văn bản như cũ
