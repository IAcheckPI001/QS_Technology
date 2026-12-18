"""P0.9, kiểm soát ghép nhóm, chứng cứ bổ sung và bảng có điều kiện."""
import pytest

from app.core.config import settings
from app.modules.chatbot.retrieval.comparison import exact_comparison
from app.modules.chatbot.retrieval.review_lookup import candidate_keys
from app.modules.chatbot.retrieval.table_columns import supplemental_display
from app.modules.chatbot.tools.comparison_answer import separate_capabilities
from app.modules.chatbot.tools.product_docs import _compose_comparison, ProductDocsTurnState
from app.modules.chatbot.schemas.system import AgentRun, AgentToolPlan, ExecutionPlan
from tests.chatbot.test_comparison_focus import request, review_lab  # noqa: F401
from tests.chatbot.test_axis_lookup import make_state

QUESTION = "So sánh F54 và F86 về RTCP khi dùng EtherCAT"
SOURCES = {
    "S4": "| Specification | F86 | F54 |\n|---|---|---|\n| RTCP | (Option) | ✗ |",
    "S9": "| Specification | F54 | F86 |\n|---|---|---|\n"
          "| Control Interface | Pulse Train (Standard) | Pulse Train (Standard) · EtherCAT (Optional) |",
}
TABLE = ("| Specification | F54 | F86 | F10T |\n|---|---|---|---|\n"
         "| Monitor | 5 inches | 8 inches | 10.4 inches (Touch screen) |\n| Extra | 1 | 2 | 3 |")
REVIEW = "F10T và F86 đều 6 trục. F10T có màn hình 10,4 inch. F86 có màn hình 8 inch."


@pytest.mark.parametrize("original,match", [
    ("F86 hay F54, tôi muốn biết điểm khác biệt chính", True),
    ("So sánh các thông số chính của F86 với F54", True),
    ("Khác biệt giữa F54 và F86", True),
    ("Khác biệt giữa F54 và F86 khi lắp PLC", False),
    ("F86 hay F54, tôi muốn biết điểm khác biệt chính về RTCP", False),
    ("So sánh những điểm khác biệt chính giữa F54 và F86 nếu không có ATC", False),
    ("F54 hay F86, cái nào phù hợp hơn?", False),
])
def test_overview_scope(review_lab, monkeypatch, original, match):
    q = "So sánh bộ điều khiển F54 và F86"
    monkeypatch.setattr(settings, "crm_comparison_context_lab", False)
    assert not exact_comparison(request(q, original))
    monkeypatch.setattr(settings, "crm_comparison_context_lab", True)
    assert exact_comparison(request(q, original)) is match
    args = ("product_catalog", ["F54", "F86"], False, None)
    keys = candidate_keys(q, *args)
    assert len(keys) <= 104
    assert (keys == candidate_keys(original, *args)) is match


def display(review, table=TABLE):
    return supplemental_display(table, ["F86", "F10T"], review, lambda c: [c] if c.startswith("F") else [])


def test_display_only_from_aligned_nonconflicting_evidence():
    output = display(REVIEW)
    assert "Touch screen" in output and "Extra" not in output and "F54" not in output
    for other in (REVIEW.replace("10,4", "8"), REVIEW + " Không có cảm ứng.",
                  REVIEW.replace("F86 có", "F54 có"), REVIEW + " F86 dùng 7 inch."):
        assert display(other) is None
    assert display(REVIEW, TABLE + "\n" + TABLE) is None
    assert display(REVIEW, TABLE.replace("F86", "F54")) is None
    assert display(REVIEW, TABLE.replace("(Touch screen)", "(chưa xác minh)")) is None


def test_conditional_table_uses_visible_sources_only(review_lab, monkeypatch):
    state = make_state(QUESTION)
    state.agent = AgentRun(final_reason="answered")
    state.agent.add_source_texts(SOURCES)
    plan = ExecutionPlan(tasks=[dict(task_id="doc", kind="retrieve", sub_query_ids=["q1"])])
    turn = state.agent.ensure_tool_state(ProductDocsTurnState)
    turn.plans.append(AgentToolPlan(tool_call_id="call", plan=plan, question=QUESTION,
                                   product_models=["F54", "F86"]))
    monkeypatch.setattr(settings, "crm_comparison_context_lab", False)
    assert _compose_comparison(state, "original") == "original"
    monkeypatch.setattr(settings, "crm_comparison_context_lab", True)
    result = _compose_comparison(state, "original")
    assert "| RTCP | Không hỗ trợ [S4] | Tùy chọn [S4] |" in result
    assert "Chưa xác nhận" in result and "[S9]" in result
    assert "RTCP khi dùng EtherCAT" not in result
    state.agent.source_texts.pop("S9")
    assert _compose_comparison(state, "original") == "original"
    state.agent.add_source_texts(SOURCES)
    turn.plans *= 2
    assert _compose_comparison(state, "original") == "original"


def test_combination_requires_unambiguous_evidence():
    for additional in ["Có RTCP khi dùng EtherCAT.", SOURCES["S4"].replace("(Option)", "✗")]:
        assert separate_capabilities(QUESTION, ["F54", "F86"], {**SOURCES, "S6": additional}) is None
    assert separate_capabilities("F86 với F54 có hỗ trợ RTCP khi dùng EtherCAT không?",
                                 ["F54", "F86"], SOURCES)
    assert separate_capabilities(QUESTION, ["F54", "F10T"], SOURCES) is None
    assert separate_capabilities(QUESTION + " nếu bật PLC", ["F54", "F86"], SOURCES) is None
    assert separate_capabilities(QUESTION.replace("RTCP", "DWO"), ["F54", "F86"],
                                 {k: v.replace("RTCP", "DWO") for k, v in SOURCES.items()})


def test_display_rendered_in_right_column_only():
    from app.modules.chatbot.tools.comparison_answer import restore_display

    answer = "| Thông số | F10T | F86 |\n|---|---|---|\n| Màn hình | 10,4 inch [S1] | 8 inch [S1] |"
    models = ["F86", "F10T"]
    sources = {"S1": REVIEW, "S7": display(REVIEW)}
    restored = restore_display(answer, models, sources, "S1")
    assert "| 10,4 inch cảm ứng [S1][S7] | 8 inch [S1][S7] |" in restored
    assert restore_display(answer, models, {"S1": REVIEW}, "S1") == answer
    assert restore_display(answer, models, sources, "S3") == answer
    wrong = answer.replace("10,4", "9")
    assert restore_display(wrong, models, sources, "S1") == wrong
