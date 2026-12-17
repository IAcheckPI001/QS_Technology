"""P1.4.9 ràng buộc điều kiện ở bước phân tích, dùng bản duyệt và chỉ thị sinh."""
import asyncio

import pytest

from app.core.config import settings
from app.modules.chatbot.analysis.standalone_lookup import check_technical_intent, technical_topic
from app.modules.chatbot.prompts.answer_conditions import condition_prompt
from app.modules.chatbot.retrieval.review_lookup import matches_review
from app.modules.chatbot.retrieval.review_paraphrase import allow_expansion, changed_scope, task
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import ConversationMessage
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from app.modules.chatbot.stages.answer_composer import AnswerComposer
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from tests.chatbot.agent_fakes import ScriptedToolProvider, analysis_output, sub_query
from tests.chatbot.test_axis_lookup import execute
from tests.chatbot.test_standalone_lookup import crm, lab  # noqa: F401


@pytest.fixture(autouse=True)
def conditions(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_conditions_enabled", True)
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", True)


@pytest.mark.parametrize(("q", "model", "kind", "intent"), [
    ("Cách sao chép tệp từ bộ điều khiển F54 vào USB?", "F54", "usb_export", "guide.operation"),
    ("Hướng dẫn copy file từ bộ nhớ F86 sang USB với ạ.", "F86", "usb_export", "guide.operation"),
    ("F10T làm thế nào để vừa gia công vừa xem mô phỏng đường chạy dao?", "F10T", "live_simulation", "guide.operation"),
    ("F86 đang gia công, có thể xem mô phỏng cùng lúc không?", "F86", "live_support", "lookup.product_info"),
    ("Bộ điều khiển F86 tìm ngõ ra điều tốc, không hỏi chân phản hồi đạt tốc độ.", "F86", "speed_output", "guide.installation"),
    ("Màn hình F54 có cảm ứng đa điểm không?", "F54", "multitouch", "lookup.product_info"),
    ("F86 có cảm ứng khi đeo găng tay không?", "F86", "gloves", "lookup.product_info"),
    ("F10T có tính năng quản lý tuổi thọ dao theo số lần gia công không?", "F10T", "tool_count", "lookup.product_info"),
    ("F10T có quản lý tuổi thọ dao theo thời gian không?", "F10T", "tool_time", "lookup.product_info"),
])
def test_keeps_conditions(q, model, kind, intent):
    state = crm(q)
    assert execute(state, None)[0] == 0
    sub, = state.analysis.sub_queries
    assert sub.intent == intent and sub.retrieval_scope.model_filter == [model]
    assert sub.standalone_query == q and task(q, [model]) == kind
    assert not allow_expansion(q, q, [model])


@pytest.mark.parametrize("q", [
    "F54 đang gia công, có thể xem mô phỏng cùng lúc bằng USB không?",
    "F86 có cảm ứng đa điểm không khi dùng bút?",
    "Cách copy chương trình từ F86 sang F54 qua USB?",
    "Hướng dẫn copy file từ bộ nhớ F86 sang USB rồi chạy thử.",
    "F10T tìm chân điều tốc và chân phản hồi đạt tốc độ.",
    "F86 có hỗ trợ cảm ứng khi đeo găng tay không và giá bao nhiêu?",
    "Màn hình F54 có cảm ứng đa điểm không khi đổi phần mềm?",
    "Kích thước lỗ khoét của bộ điều khiển F54 là bao nhiêu?",
    "Có thể chuyển chương trình từ USB hoặc mạng vào F86 không?",
])
def test_no_compound_shortcut(q):
    assert execute(crm(q), None)[0] == 1


@pytest.mark.parametrize(("left", "right"), [
    ("Cách chép file từ F86 ra USB?", "Cách chép file từ USB vào bộ nhớ F86?"),
    ("F86 có hỗ trợ cảm ứng đa điểm không?", "F86 có màn hình cảm ứng không?"),
    ("F86 có hỗ trợ cảm ứng đa điểm không?", "F86 có cảm ứng khi đeo găng tay không?"),
    ("F86 có quản lý tuổi thọ dao theo thời gian không?", "F86 có quản lý tuổi thọ dao theo số lần gia công không?"),
    ("F86 tìm chân điều tốc, không hỏi chân phản hồi đạt tốc độ.",
     "F86 tìm chân phản hồi đạt tốc độ, không hỏi chân điều tốc."),
    ("F86 vừa chạy máy thật vừa xem mô phỏng chương trình?", "F86 xem mô phỏng chương trình mà không chạy máy thật?"),
])
def test_even_same_vector_cannot_reverse_or_drop_condition(left, right):
    for q, other in ((left, right), (right, left)):
        assert changed_scope(q, other, ["F86"])
        assert not matches_review(q, other, models=["F86"], similarity=1, expand=True)


def test_size_is_not_cutout():
    q = "Xin hỏi kích thước tổng thể của bộ điều khiển F54 là bao nhiêu?"
    assert execute(crm(q), None)[0] == 0 and task(q, ["F54"]) == "size"
    assert allow_expansion(q, "F54 có kích thước bao nhiêu?", ["F54"])
    assert not allow_expansion(q, "Kích thước màn hình F54 bao nhiêu inch?", ["F54"])


@pytest.mark.parametrize("flag", ["conditions", "preserve_query", "semantic_key", "paraphrase"])
def test_gate(monkeypatch, flag):
    q = "Cách copy file từ F86 ra USB?"
    monkeypatch.setattr(settings, f"crm_review_{flag}_enabled", False)
    assert task(q, ["F86"]) is None and execute(crm(q), None)[0] == 1


@pytest.mark.parametrize(("q", "intent"), [
    ("F10T bù mòn dao trục X tính theo bán kính hay đường kính, quy định chỗ nào?", "guide.operation"),
    ("F10T cài đặt thứ tự về gốc các trục ở mục nào?", "guide.configuration"),
])
def test_post_analysis_checks_both_texts(q, intent):
    item = sub_query(q, "lookup.product_info", ["F10T"])
    state = crm(q)
    provider = ScriptedToolProvider(analysis_outputs=[analysis_output(item)])
    asyncio.run(AnalysisStage(provider).execute(state))
    assert len(provider.analysis_messages) == 1
    sub, = state.analysis.sub_queries
    assert sub.intent == intent and sub.retrieval_scope.targets[0].domain == "technical_docs"
    assert technical_topic(q) == intent
    for other in [dict(item, history_conflict=True), dict(item, product_models=["F86"]),
                  dict(item, standalone_query="F10T có bao nhiêu trục?")]:
        assert check_technical_intent(crm(q), [other]) == [other]
    assert check_technical_intent(crm(q), [item, item]) == [item, item]
    state = crm(q)
    state.context.conversation.history.append(ConversationMessage(role="user", message_id="past", content="F86"))
    assert check_technical_intent(state, [item]) == [item]


def test_prompt_scope_and_user_content(monkeypatch):
    q = "F86 đang gia công, có thể xem mô phỏng cùng lúc không?"
    tag = "kiểm nội dung lạ"
    assert not condition_prompt("Xin chào", [])
    test = condition_prompt(tag, [q])
    assert "đồng thời" in test and tag not in test
    state = crm(q)
    execute(state, None)
    asyncio.run(ExecutionStage().execute(state))
    monkeypatch.setattr("app.modules.chatbot.stages.answer_composer.serialize_turn",
                        lambda *args, **kwargs: ([], [{"query": q, "sources": []}]))
    composer = AnswerComposer(None)

    def prompt():
        return composer.build_messages(state)[0]["content"]

    assert test in prompt()
    state.request_context.widget_agent = True
    assert test not in prompt()
    state.request_context.widget_agent = False
    state.request_context.channel = ChannelType.WEBSITE
    assert test not in prompt()
