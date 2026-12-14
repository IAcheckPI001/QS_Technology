"""Mục 1 sau thống kê 2026-12-04: số đo message tool trong trace, họ tên ghép sẵn (LC-18),
báo thiếu lượt phân trang (LC-19), lựa chọn đang chờ và trần hỏi lại (LC-20 A + C)."""

import asyncio
import json
from dataclasses import replace

from app.core.tracing import Trace, activate
from app.modules.chatbot.agent.prompts import CLARIFY_LIMIT_NOTE, render_session_state
from app.modules.chatbot.clarification.state_update import merge_facts, update_agent_conversation_state
from app.modules.chatbot.schemas.system import (
    ChoiceOption,
    ConversationState,
    PendingChoice,
    SessionFacts,
    ToolMemory,
)
from app.modules.chatbot.schemas.system.facts import MAX_CHOICE_ASKS
from app.modules.chatbot.stages.context_loader import load_conversation_state
from app.modules.chatbot.tools import ToolOutcome, ToolRegistry
from app.modules.chatbot.tools.crm_query import (
    AppliedRawQuery,
    QueryOutput,
    query_memory,
    with_full_names,
    with_paging,
)
from app.modules.chatbot.tools.product_docs import (
    DocsCandidate,
    DocsClarification,
    ProductDocsAskOutput,
    docs_memory,
)
from tests.chatbot.agent_fakes import ScriptedToolProvider, agent_runner, answer, calls, crm_state, echo_tool


def _query(rows, *, dataset="customers", total=None, limit=50, offset=0, filters=("status eq waiting",)):
    total = len(rows) if total is None else total
    has_more = offset + len(rows) < total
    return QueryOutput(
        applied=AppliedRawQuery(dataset=dataset, mode="list", filters=list(filters), date_range=None,
                                order_by=[], limit=limit, offset=offset),
        columns=sorted({key for row in rows for key in row}),
        rows=rows, returned=len(rows), total=total, has_more=has_more,
        next_offset=offset + len(rows) if has_more else None,
    )


def _people(*names, active=True):
    return [
        {"user_id": f"u{i}", "user_id.username": f"user{i}@qstcnc.com", "user_id.is_active": active,
         "first_name": first, "last_name": last}
        for i, (last, first) in enumerate(names, 1)
    ]


def _choice(*keys, kind="model", attempts=1):
    return PendingChoice(kind=kind, source_tool="product_docs_ask", attempts=attempts,
                         options=[ChoiceOption(n=i, label=f"Astro {key}", key=key) for i, key in enumerate(keys, 1)])


# ---------------------------------------------------------------- số đo message tool trong trace


def test_rendered_message_reports_tokens_and_truncation():
    full = ToolOutcome(tool_call_id="c1", name="crm_query", output=_query([{"code": f"C{i}"} for i in range(30)]))
    whole = full.render_message(100_000, len)
    assert whole.tokens == len(whole.content) and not whole.truncated and not whole.too_large

    cut = full.render_message(600, len)
    assert cut.truncated and not cut.too_large and json.loads(cut.content)["truncated"] is True
    kept = len(json.loads(cut.content)["rows"])
    assert cut.trace_attributes() == {"output_tokens": len(cut.content), "truncated": True,
                                      "fetched_rows": 30, "visible_rows": kept, "omitted_rows": 30 - kept}

    too_large = full.render_message(20, len)
    assert too_large.too_large and json.loads(too_large.content) == {"error": "tool_output_too_large"}
    assert too_large.trace_attributes()["output_too_large"] is True

    error = ToolOutcome(tool_call_id="c2", name="crm_query", error_code="tool_failed").render_message(100, len)
    assert error.content == '{"error": "tool_failed"}' and error.tokens == len(error.content)
    assert full.message_content(100_000, len) == whole.content        # API cũ giữ nguyên


def test_runner_writes_message_size_on_the_tool_span():
    provider = ScriptedToolProvider([calls(("c1", "echo", {"text": "xin chào"})), answer("xong")])
    trace = Trace("req-trace-size")

    async def collect():
        return [chunk async for chunk in agent_runner(provider, ToolRegistry([echo_tool()])).run(crm_state())]

    with activate(trace):
        assert asyncio.run(collect()) == ["xong"]

    [tool_span] = [item for item in trace.spans if item.kind == "tool"]
    sent = next(m["content"] for m in provider.calls[1].messages if m["role"] == "tool")
    assert tool_span.attributes["truncated"] is False
    assert tool_span.attributes["output_tokens"] > 0
    assert "xin chào" not in str(tool_span.attributes)            # chỉ số đo, không có nội dung
    assert sent.startswith('{"text": "xin chào"')


# ---------------------------------------------------------------- LC-18: họ tên ghép sẵn


def test_full_name_is_last_name_then_first_name_next_to_the_pair():
    columns, rows = with_full_names(
        ["user_id", "first_name", "last_name", "user_id.username"],
        [{"user_id": "u1", "first_name": "Hiếu", "last_name": "Nguyễn Ngọc", "user_id.username": "h"},
         {"user_id": "u2", "first_name": "An", "last_name": None, "user_id.username": "a"},
         {"user_id": "u3", "first_name": None, "last_name": None, "user_id.username": "x"}],
    )
    assert columns == ["user_id", "first_name", "last_name", "full_name", "user_id.username"]
    assert [row["full_name"] for row in rows] == ["Nguyễn Ngọc Hiếu", "An", None]


def test_full_name_through_a_join_and_never_over_a_real_column():
    columns, rows = with_full_names(
        ["code", "assigned_sales_id.last_name", "assigned_sales_id.first_name"],
        [{"code": "C1", "assigned_sales_id.last_name": "Trần Thị", "assigned_sales_id.first_name": "Phương"}],
    )
    assert columns[-1] == "assigned_sales_id.full_name" and rows[0]["assigned_sales_id.full_name"] == "Trần Thị Phương"

    real = ["full_name", "first_name", "last_name"]
    assert with_full_names(real, [{"full_name": "Ho Tuyen Lam", "first_name": "a", "last_name": "b"}]) == (
        real, [{"full_name": "Ho Tuyen Lam", "first_name": "a", "last_name": "b"}],
    )
    only_last = ["last_name", "x.first_name"]                  # không cùng tiền tố: không ghép
    assert with_full_names(only_last, [{"last_name": "a", "x.first_name": "b"}])[0] == only_last


# ---------------------------------------------------------------- LC-19: thiếu lượt phân trang


def test_paging_hint_when_remaining_pages_exceed_remaining_crm_queries():
    output = with_paging(_query([{"code": f"C{i}"} for i in range(50)], total=450), queries_left=3)
    assert (output.pages_left, output.crm_queries_left) == (8, 3)
    assert output.paging_hint.startswith("Còn 400 dòng (8 trang) nhưng lượt chỉ còn 3 lần gửi CRM")
    assert "aggregate" in output.paging_hint
    payload = output.to_llm(100_000, len)
    assert payload["paging_hint"] == output.paging_hint and payload["pages_left"] == 8


def test_no_hint_when_pages_fit_or_list_is_complete():
    enough = with_paging(_query([{"code": "C1"}] * 50, total=120), queries_left=3)
    assert (enough.pages_left, enough.crm_queries_left, enough.paging_hint) == (2, 3, None)
    assert "paging_hint" not in enough.to_llm(100_000, len)

    done = with_paging(_query([{"code": "C1"}] * 5), queries_left=0)
    assert (done.pages_left, done.paging_hint) == (None, None)
    assert "pages_left" not in done.to_llm(100_000, len)         # không thêm khoá rỗng cho mọi output

    exhausted = with_paging(_query([{"code": "C1"}] * 50, total=60, offset=0), queries_left=-1)
    assert exhausted.crm_queries_left == 0 and exhausted.paging_hint is not None


# ---------------------------------------------------------------- LC-20 A: lựa chọn từ output tool


def test_person_lookup_with_several_active_staff_becomes_a_choice():
    output = _query(_people(("Nguyễn Ngọc", "Hiếu"), ("Lê Minh", "Hiếu")), dataset="user_profiles",
                    filters=("first_name contains Hiếu",))
    choice = query_memory(output).choice
    assert choice.kind == "person" and choice.source_tool == "crm_query"
    assert [(item.n, item.label, item.key) for item in choice.options] == [
        (1, "Nguyễn Ngọc Hiếu", "user1@qstcnc.com"), (2, "Lê Minh Hiếu", "user2@qstcnc.com"),
    ]

    one = _query(_people(("Nguyễn Ngọc", "Hiếu")), dataset="user_profiles", filters=("first_name contains Hiếu",))
    assert query_memory(one).choice is None
    customers = _query([{"id": "c1", "code": "C1"}, {"id": "c2", "code": "C2"}])
    assert query_memory(customers).choice is None


def test_docs_clarification_candidates_become_a_model_choice():
    output = ProductDocsAskOutput(status="needs_clarification", clarification=DocsClarification(
        reason="ambiguous_model", blocking=True,
        candidates=[DocsCandidate(code=code, name=f"Astro {code}") for code in ("6AV", "6AH", "6AVE", "6AHE")],
    ))
    choice = docs_memory(output).choice
    assert choice.kind == "model" and [item.key for item in choice.options] == ["6AV", "6AH", "6AVE", "6AHE"]
    assert docs_memory(ProductDocsAskOutput(status="no_docs")).choice is None


def test_pending_choice_lives_one_turn_and_counts_repeated_asks():
    asked = merge_facts(SessionFacts(), [ToolMemory(choice=_choice("6AV", "6AH"))], "staff-1", "ambiguous")
    assert asked.pending_choice.attempts == 1 and asked.pending_choice.asked_turn == 1

    again = merge_facts(asked, [ToolMemory(choice=_choice("6AH", "6AV"))], "staff-1", "ambiguous")
    assert again.pending_choice.attempts == 2                   # cùng tập lựa chọn, thứ tự không quan trọng

    other = merge_facts(again, [ToolMemory(choice=_choice("F86", "F54"))], "staff-1", "ambiguous")
    assert other.pending_choice.attempts == 1

    answered = merge_facts(other, [ToolMemory(choice=_choice("F86", "F54"))], "staff-1", "answered")
    assert answered.pending_choice is None                       # không kết thúc bằng hỏi lại: xoá

    new_owner = merge_facts(again, [ToolMemory(choice=_choice("6AV", "6AH"))], "staff-2", "ambiguous")
    assert new_owner.pending_choice.attempts == 1                # đổi nhân viên: không đếm tiếp


def test_pending_choice_round_trips_and_is_rendered_with_its_rule():
    facts = merge_facts(SessionFacts(), [ToolMemory(choice=_choice("6AV", "6AH"))], "s", "ambiguous")
    state = ConversationState(facts=facts)
    loaded, dropped = load_conversation_state(state.model_dump(mode="json"))
    assert loaded.facts == facts and dropped == []
    old, _ = load_conversation_state({"facts": {"turn": 3, "entities": []}})   # bản ghi trước LC-20
    assert old.facts.pending_choice is None

    text = render_session_state(facts, len, budget=10_000)
    assert "chọn model (product_docs_ask, lần hỏi thứ 1)" in text
    assert '1. "Astro 6AV" (6AV)' in text and '2. "Astro 6AH" (6AH)' in text
    assert "gọi lại product_docs_ask với mã trong ngoặc" in text and "coi là câu hỏi mới" in text


# ---------------------------------------------------------------- LC-20 C: trần hỏi lại trong runner


def _ambiguous_tool(*keys):
    return replace(
        echo_tool(),
        progress=lambda output: "ambiguous",
        remember=lambda output: ToolMemory(choice=_choice(*keys)),
    )


def _turn(previous: PendingChoice | None, *keys):
    state = crm_state("Astro 6A")
    state.principal = state.principal.model_copy(update={"acting_user_id": "staff-1"})
    state.context.conversation.state = ConversationState(
        facts=SessionFacts(turn=1, owner="staff-1", pending_choice=previous),
    )
    provider = ScriptedToolProvider([calls(("c1", "echo", {"text": "6A"})), answer("Bạn muốn xem model nào?")])

    async def collect():
        return [chunk async for chunk in agent_runner(provider, ToolRegistry([_ambiguous_tool(*keys)])).run(state)]

    asyncio.run(collect())
    final_system = [m["content"] for m in provider.calls[-1].messages if m["role"] == "system"]
    return state, final_system


def test_third_ask_of_the_same_options_is_replaced_by_a_list():
    state, system = _turn(_choice("6AV", "6AH", attempts=MAX_CHOICE_ASKS), "6AV", "6AH")
    assert state.agent.final_reason == "ambiguous"
    assert system[-1] == CLARIFY_LIMIT_NOTE.format(attempts=MAX_CHOICE_ASKS)


def test_second_ask_or_new_options_still_ask():
    _, system = _turn(_choice("6AV", "6AH", attempts=1), "6AV", "6AH")
    assert not any(item.startswith("Đã hỏi nhân viên chọn") for item in system)

    _, system = _turn(_choice("F86", "F54", attempts=MAX_CHOICE_ASKS), "6AV", "6AH")
    assert not any(item.startswith("Đã hỏi nhân viên chọn") for item in system)


def test_runner_turn_stores_the_choice_for_the_next_turn():
    state, _ = _turn(None, "6AV", "6AH")
    next_state = update_agent_conversation_state(state, [])
    assert next_state.facts.pending_choice.attempts == 1
    assert [item.key for item in next_state.facts.pending_choice.options] == ["6AV", "6AH"]
