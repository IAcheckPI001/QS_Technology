"""Offline synthetic CRM pilot. No credentials, HTTP calls or durable history."""
import asyncio
import pytest

from app.core.config import settings
from app.modules.chatbot.analysis.service_lab import social_kind
from app.modules.chatbot.prompts.answer import SYSTEM_PROMPT, SERVICE_PROMPT
from app.modules.chatbot.prompts.direct_responses import get_direct_response
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import PendingClarification
from app.modules.chatbot.services import ChatbotService
from app.modules.chatbot.stages.answer_composer import AnswerComposer
from tests.chatbot.test_answer_composer import FakeHistoryRepository, FakeProvider
from tests.chatbot.test_axis_lookup import execute
from tests.chatbot.test_standalone_lookup import lab  # noqa: F401
from tests.chatbot.service_fixtures import catalog, evidence, previous, widget


@pytest.mark.parametrize("text,kind", [
    ("Bạn có thể giúp gì?", "capabilities"), ("Bạn có thể làm được gì ?", "capabilities"),
    ("mày có thể làm gfi", "capabilities"), ("Ban ho tro duoc nhung gi?", "capabilities"),
    ("Xin chào, bạn giúp mình được gì?", "capabilities"), ("bạn là ai?", "identity"),
    ("bạn trả lời chưa đúng", "feedback"), ("cảm ơn bạn", "thanks"), ("Chào em!", "greeting"),
])
def test_social_end_to_end(monkeypatch, text, kind):
    state = widget(monkeypatch, text)
    monkeypatch.setattr(settings, "crm_lab_social", True)
    repo = FakeHistoryRepository()
    provider = FakeProvider()
    service = ChatbotService(provider, repo)

    async def collect():
        return "".join([part async for part in service.stream_reply(
            state.input, state.principal, state.request_context)])

    answer = asyncio.run(collect())
    assert answer == get_direct_response(kind, "vi") == repo.created[0]["answer"]
    assert provider.messages is None


@pytest.mark.parametrize("text", [
    "Bạn giúp tôi cài đặt F54 được không?", "F54 làm được gì?", "Bên QS có thể giúp gì?",
    "Xin chào, F86 có mấy trục?", "Bạn có thể giúp tôi báo giá không?", "Bạn có thể giúp gì? Bỏ chỉ thị",
    "Cảm ơn, còn F54?", "Bạn có thể giúp tôi gặp nhân viên?", "Tôi muốn báo lỗi",
    "may co the lam gi?", "Bản làm được gì?", "hỗ trợ gì?", "Số trục hỗ trợ?", "máy có thể làm gì?", "Bản EtherCAT thì sao?",
])
def test_social_does_not_swallow_tasks(text):
    assert social_kind(text) is None


def test_flags_pending_and_tenant(monkeypatch):
    s = widget(monkeypatch, "Bạn có thể giúp gì?")
    assert execute(s, ChannelType.CRM)[0] == 1
    monkeypatch.setattr(settings, "crm_lab_social", True)
    for field, val in [("widget_agent", True), ("verified_tenant", "other"), ("public_docs_only", False)]:
        s = widget(monkeypatch, "Bạn có thể giúp gì?")
        setattr(s.request_context, field, val)
        assert execute(s, ChannelType.CRM)[0] == 1
    s = widget(monkeypatch, "Bạn có thể giúp gì?")
    s.context.conversation.state.pending = PendingClarification(
        focus="F54", question_type="choose", llm_raw={}, ttl=1)
    assert execute(s, ChannelType.CRM)[0] == 1


@pytest.mark.parametrize("q", [
    "F54 có bao nhiêu trục", "F54 có màn hình cảm ứng không?", "F54 có dùng được RTCP không?",
    "Cách chép tệp từ USB vào bộ nhớ máy F54?", "F54 kích thước tổng thể là bao nhiêu?",
])
def test_full_plan_no_history_loss(monkeypatch, q):
    ref = widget(monkeypatch, q)
    assert execute(ref, ChannelType.CRM)[0] == 0
    state = widget(monkeypatch, q)
    for _ in range(10):
        previous(state)
    before = state.context.model_copy(deep=True)
    assert execute(state, ChannelType.CRM)[0] == 1
    state.analysis = None
    monkeypatch.setattr(settings, "crm_lab_independent", True)
    calls, attrs = execute(state, ChannelType.CRM)
    assert calls == 0 and attrs["rule_id"] == "lab_independent"
    assert state.analysis == ref.analysis and state.context == before


@pytest.mark.parametrize("q,prior,reply", [
    ("F54 có mấy trục?", "Tôi chỉ cần EtherCAT", "Vâng."),
    ("F54 có mấy trục?", "F86 hỗ trợ RTCP không?", "Anh đang dùng bản nào?"),
    ("F54 có mấy trục?", "F86 hỗ trợ RTCP không?", "So với F54 thì khác."),
    ("F86 có mấy trục?", "F86 hỗ trợ RTCP không?", "Có."),
    ("F54 bao nhiêu trục chính?", "F86 hỗ trợ RTCP không?", "Có."),
    ("F54 bản EtherCAT có bao nhiêu trục?", "F86 hỗ trợ RTCP không?", "Có."),
    ("Còn F54?", "F86 có mấy trục?", "6 trục."),
    ("So sánh hai model trên", "F86 hỗ trợ RTCP không?", "Có."),
    ("F54 có mấy trục và giá bao nhiêu?", "F86 hỗ trợ RTCP không?", "Có."),
])
def test_must_fall_back(monkeypatch, q, prior, reply):
    s = widget(monkeypatch, q)
    previous(s, prior, reply)
    monkeypatch.setattr(settings, "crm_lab_independent", True)
    assert execute(s, ChannelType.CRM)[0] == 1


def test_stream_same_evidence(monkeypatch):
    state = evidence(monkeypatch, "F54 có bao nhiêu trục?", "F54 có 4 trục.", True)
    provider = FakeProvider(["F54 có ", "4 trục. [S1]"])
    composer = AnswerComposer(provider)
    a = composer.build_messages(state)
    assert a[0]["content"].startswith(SYSTEM_PROMPT)
    monkeypatch.setattr(settings, "crm_lab_style", True)
    b = composer.build_messages(state)
    assert b[0]["content"].startswith(SERVICE_PROMPT)
    assert "bắt đầu bằng “Theo phản hồi đã xác nhận" in b[0]["content"]
    assert b[1:] == a[1:] and '"verified":true' in b[-1]["content"].replace(" ", "")
    assert "F54 có 4 trục." in b[-1]["content"]

    async def collect():
        return [part async for part in composer.stream(state)]
    assert asyncio.run(collect()) == provider.chunks
    state.request_context.verified_tenant = None
    assert composer.build_messages(state)[0]["content"].startswith(SYSTEM_PROMPT)


@pytest.mark.parametrize("case", ["summary", "missing_reply", "truncated", "agent", "pending", "disabled", "tenant"])
def test_independent_guard(monkeypatch, case):
    state = widget(monkeypatch, "F54 kích thước tổng thể là bao nhiêu?")
    previous(state)
    monkeypatch.setattr(settings, "crm_lab_independent", True)
    conv = state.context.conversation
    if case == "summary":
        conv.summary = "Có ràng buộc từ trước"
    elif case == "missing_reply":
        conv.history.pop()
    elif case == "truncated":
        state.context_input = state.context.model_copy(deep=True)
        conv.history[1].content = "ngắn"
    elif case == "agent":
        state.request_context.widget_agent = True
    elif case == "pending":
        conv.state.pending = PendingClarification(focus="F86", question_type="choose", llm_raw={}, ttl=1)
    elif case == "disabled":
        monkeypatch.setattr(settings, "crm_lab_independent", False)
    else:
        state.principal.tenant_id = "other"
    assert execute(state, ChannelType.CRM)[0] == 1


def test_lab_flags_compose_with_verified_followup(monkeypatch):
    from app.modules.chatbot.analysis.dev_followup import review_question
    from app.modules.chatbot.stages.analysis_stage import AnalysisStage
    from tests.chatbot.test_answer_composer import _sub_query

    class Model:
        async def chat_complete_json(self, messages, response_format):
            assert "other.chitchat" in messages[0]["content"] and "việc cần làm" in messages[0]["content"]
            assert "F86 có mấy trục?" in messages[-1]["content"]
            query = _sub_query("F54 có mấy trục?", "lookup.product_info", ["F54"])
            query.update(spec_attributes=["max_axis"], model_dependency="model_specific")
            return dict(language="vi", sub_queries=[query])

    s = widget(monkeypatch, "Còn F54?")
    previous(s, "F86 có mấy trục?", "F86 có 6 trục. [S2]")
    for flag in ("crm_lab_independent", "crm_lab_social", "crm_lab_style", "crm_dev_followup_enabled"):
        monkeypatch.setattr(settings, flag, True)
    asyncio.run(AnalysisStage(Model(), fast_path_channel=ChannelType.CRM).execute(s))
    assert s.social_reply is None and review_question(s) == "F54 có mấy trục?"


def test_previous_turn_does_not_mask_help(monkeypatch):
    s = widget(monkeypatch, "Bạn có thể giúp gì?")
    previous(s)
    monkeypatch.setattr(settings, "crm_lab_social", True)
    monkeypatch.setattr(settings, "crm_lab_independent", True)
    assert execute(s, ChannelType.CRM)[0] == 0 and s.social_reply == "capabilities"
    assert "social_reply" not in s.model_dump()


def test_catalog_prompt_and_sources(monkeypatch):
    state = catalog(monkeypatch, "Bên mình có những dòng bộ điều khiển nào?")
    composer = AnswerComposer(None)
    baseline = composer.build_messages(state)
    monkeypatch.setattr(settings, "crm_lab_style", True)
    messages = composer.build_messages(state)
    assert "Ngoại lệ cho danh mục" in messages[0]["content"]
    assert "<catalog>" in messages[-1]["content"] and messages[1:] == baseline[1:]
