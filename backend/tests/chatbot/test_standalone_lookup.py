"""P1.4.8 giữ nghĩa trong một lượt CRM độc lập và dùng lại bộ định tuyến chuẩn."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.modules.chatbot.extraction.registry import REGISTRY, extend_technical_coverage
from app.modules.chatbot.retrieval.review_paraphrase import task
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import ConversationMessage, PendingClarification
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from tests.chatbot.test_axis_lookup import execute, make_state


@pytest.fixture(autouse=True)
def lab(monkeypatch):
    for flag in ("semantic_key", "paraphrase", "preserve_query"):
        monkeypatch.setattr(settings, f"crm_review_{flag}_enabled", True)
    coverage = REGISTRY["coverage"]
    monkeypatch.setitem(coverage, "technical_docs", dict(coverage["technical_docs"]))
    extend_technical_coverage(["F54", "F86", "F10T"])


def crm(text="F54 dùng được RTCP không bạn?"):
    state = make_state(text, ChannelType.CRM)
    state.request_context = state.request_context.model_copy(update={
        "verified_tenant": "lab", "public_docs_only": True,
    })
    return state


@pytest.mark.parametrize(("text", "model", "subject", "intent"), [
    ("F54 dùng được RTCP không bạn?", "F54", "rtcp", "lookup.product_info"),
    ("Bộ điều khiển F54 có dùng được RTCP không ạ?", "F54", "rtcp", "lookup.product_info"),
    ("F86 sử dụng điện áp nguồn bao nhiêu V?", "F86", "power", "lookup.product_info"),
    ("F10T dùng được chức năng bù dao không?", "F10T", "bù dao", "lookup.product_info"),
    ("Màn hình của F86 có cảm ứng không bạn?", "F86", "touch", "lookup.product_info"),
    ("F54 kích thước tổng thể là bao nhiêu?", "F54", "size", "lookup.product_info"),
    ("F10T bù mòn dao theo trục X tính theo đường kính hay bán kính?", "F10T", "wear:x", "guide.operation"),
    ("F10T bù mòn dao theo trục Z tính theo bán kính hay đường kính?", "F10T", "wear:z", "guide.operation"),
    ("Cách chép tệp từ USB vào bộ nhớ máy F86?", "F86", "usb_import", "guide.operation"),
    ("F10T xem mô phỏng chương trình mà không chạy máy thật bằng cách nào?", "F10T", "simulate", "guide.operation"),
    ("Trên F86 ngõ nào nhận báo đạt tốc độ từ biến tần, không phải ngõ ra đặt tốc độ?", "F86", "speed_feedback", "guide.installation"),
])
def test_standalone(text, model, subject, intent):
    state = crm(text)
    calls, attrs = execute(state, None)
    assert calls == 0 and attrs["rule_id"] == "crm_standalone"
    assert state.analysis.language == "vi" and state.input.message.text == text
    sub, = state.analysis.sub_queries
    assert sub.intent == intent and sub.retrieval_scope.model_filter == [model]
    assert sub.retrieval_scope.targets[0].domain == (
        "product_catalog" if intent.startswith("lookup.") else "technical_docs"
    )
    assert task(sub.standalone_query, [model]) == subject
    if text == "F54 dùng được RTCP không bạn?":
        assert sub.standalone_query == "F54 có hỗ trợ RTCP không bạn?"
        assert sub.entities.spec_attributes == ["rtcp"]
    assert execute(state, None)[1] == {"analysis_mode": "resumed"}


@pytest.mark.parametrize("text", [
    "F54 và F86 dùng được RTCP không?", "F54 có hỗ trợ RTCP khi chạy 5 trục không?",
    "F54 có hỗ trợ TCP không, mình không hỏi RTCP?", "F54 dùng được RTCP không? Báo giá luôn.",
    "F10T bù mòn dao theo trục X và Z tính theo đường kính hay bán kính?",
    "Có hỗ trợ RTCP không?", "Does F54 support RTCP?", "F54E có hỗ trợ RTCP không?",
    "Cách chép tệp từ bộ nhớ máy F86 ra USB?", "F86 có hỗ trợ cảm ứng đa điểm không?",
    "F10T vừa chạy máy thật vừa xem mô phỏng chương trình được không?",
    "F86 cần chân đặt tốc độ cho biến tần, không phải ngõ vào báo đạt tốc độ.",
    "F86 sử dụng điện áp nguồn 24 V được không?", "F86 có hỗ trợ truyền thông Modbus không?",
])
def test_outside_scope(text):
    assert execute(crm(text), None)[0] == 1


@pytest.mark.parametrize("flag", ["semantic_key", "paraphrase", "preserve_query"])
def test_flags(monkeypatch, flag):
    monkeypatch.setattr(settings, f"crm_review_{flag}_enabled", False)
    assert execute(crm(), None)[0] == 1
    assert task("F54 dùng được RTCP không?", ["F54"]) is None


def test_context_and_security():
    state = crm()
    state.security = None
    assert execute(state, None)[0] == 1
    state = crm()
    state.request_context.widget_agent = True
    assert execute(state, None)[0] == 1
    assert execute(make_state("F54 dùng được RTCP không?", ChannelType.CRM), None)[0] == 1
    assert execute(make_state("F54 dùng được RTCP không?"), None)[0] == 1
    state = crm()
    state.context.conversation.history.append(ConversationMessage(role="user", message_id="m", content="F54"))
    assert execute(state, None)[0] == 1
    state = crm()
    state.context.conversation.state.pending = PendingClarification(
        focus="F54", question_type="choose", llm_raw={}, ttl=1,
    )
    assert execute(state, None)[0] == 1


def test_old_axis_rule_and_experimental_prompt():
    assert execute(crm("F54 có mấy trục?"), ChannelType.CRM)[1]["rule_id"] == "product_max_axis"
    stage = AnalysisStage(AsyncMock(), prompt_version="v3")
    stage.analyzer.analyze_raw = AsyncMock(return_value={"sub_queries": [], "language": "vi"})
    asyncio.run(stage.execute(crm()))
    stage.analyzer.analyze_raw.assert_awaited_once()
