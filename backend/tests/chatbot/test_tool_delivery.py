"""P0-02: dữ liệu sau khi render, không phải số dòng / nguồn trước khi cắt."""
import asyncio
import json
from uuid import UUID

import pytest

from app.core.tracing import Trace, activate
from app.modules.chatbot.reporting.raw.compile import compile_raw
from app.modules.chatbot.reporting.raw.policy import QUERYABLE_TABLES
from app.modules.chatbot.schemas.system.raw_query import RawQuery
from app.modules.chatbot.tools import ToolOutcome
from app.modules.chatbot.tools.crm_query import QueryTurnState, _output, query_memory, with_paging
from app.modules.chatbot.tools.crm_schema import SchemaOutput, TableDescription
from app.modules.chatbot.tools.product_docs import product_docs_plans
from app.util.token_counter import count_tokens
from tests.chatbot.agent_fakes import (
    FakeChunks, ScriptedToolProvider, agent_runner, analysis_output, answer, ask, calls, chunk,
    crm_state, docs_registry, sub_query, tool_messages,
)
from tests.chatbot.crm_fakes import NOW, TZ
from tests.chatbot.test_crm_query_tool import FakeCrmApi
from tests.chatbot.test_identifier_guard import _state, _tools

EXTRA = {"turn_budget": {"steps_left": 4, "tool_calls_left": 6}}


def _tokens(text):
    return count_tokens(text, "gpt-6-luna")


def _compile(**args):
    return compile_raw(RawQuery.model_validate({"dataset": "customers", "mode": "list", **args}), now=NOW, tz=TZ)


def _page(rows, *, total, offset=0, limit=50, queries=3):
    compiled = _compile(select=list(rows[0]) if rows else ["id"], limit=limit, offset=offset)
    result = _output(compiled, "customers", TZ, rows, None, [{"count": total}] if total is not None else [])
    return ToolOutcome("q1", "crm_query", output=with_paging(result, queries))


def _rows(n, width=4):
    return [
        {"id": str(UUID(int=i + 1)), **{f"c{j}": (f"Khách {i} nhóm {j} " * 3).strip() for j in range(width - 1)}}
        for i in range(n)
    ]


@pytest.mark.parametrize("width", [2, 4, 8, 12])
@pytest.mark.parametrize("total", [20, 50, 73])
def test_follow_visible_cursor_through_last_page_exactly_once(width, total):
    rows = _rows(total, width)
    read = []
    offset = 0
    for _ in range(total):
        raw = _page(rows[offset:offset + 50], total=total, offset=offset)
        message = raw.render_message(3000, _tokens, EXTRA)
        assert message.tokens == _tokens(message.content) <= 3000
        data = json.loads(message.content)
        assert data["turn_budget"] == EXTRA["turn_budget"]
        assert data["returned"] == data["visible_rows"] == len(data["rows"]) > 0
        assert data["fetched_rows"] == len(raw.output.rows) == data["visible_rows"] + data["omitted_rows"]
        assert data["total"] == total
        read.extend(data["rows"])
        assert read == rows[:len(read)]
        if not data["has_more"]:
            assert data["next_offset"] is None and not data["omitted_rows"]
            break
        assert data["next_offset"] == len(read) > offset
        assert data["pages_left"] == -(-(total - len(read)) // data["returned"])
        assert ("paging_hint" in data) == (data["pages_left"] > data["crm_queries_left"])
        offset = data["next_offset"]
    assert read == rows


def test_last_page_cut_retains_remaining_calls_and_original_page():
    raw = _page(_rows(25), total=75, offset=50, queries=1)
    message = raw.render_message(650, _tokens, EXTRA)
    visible = raw.delivered(message).output
    assert message.truncated and visible.has_more and visible.paging_hint
    assert visible.next_offset == 50 + visible.returned < 75
    assert visible.crm_queries_left == 1
    assert not raw.output.has_more and raw.output.next_offset is None and len(raw.output.rows) == 25
    assert len(query_memory(visible).entities) == visible.returned < 10


@pytest.mark.parametrize(("n", "total", "more", "cursor"), [
    (0, 0, False, None), (0, 20, True, None), (3, None, False, None),
    (5, None, True, 5), (5, 1, True, 5), (5, 6, True, 5),
])
def test_unknown_or_conflicting_count_never_creates_stationary_offset(n, total, more, cursor):
    result = _page(_rows(n), total=total, limit=5).render_message(3000, _tokens, EXTRA)
    data = json.loads(result.content)
    assert (data["has_more"], data["next_offset"]) == (more, cursor)
    if total is None or total < n:
        assert data["total"] is None and "pages_left" not in data
        assert query_memory(result.visible).lookup.total is None
    if more and cursor is None:
        assert data["paging_hint"]


def test_offset_ceiling_and_no_room_to_stabilize_do_not_suggest_invalid_page():
    for offset in (995, 996, 1000):
        data = _page(_rows(5), offset=offset, total=1020).output.to_llm(3000, _tokens)
        assert data["has_more"]
        if offset == 995:
            assert data["next_offset"] == 1000
        else:
            assert data["next_offset"] is None and data["paging_hint"]
    compiled = _compile(select=[f"c{i}" for i in range(12)])
    assert not compiled.stable_order and len(compiled.body["select"]) == 12
    data = _output(compiled, "customers", TZ, [{}], None, [{"count": 50}]).to_llm(3000, _tokens)
    assert data["has_more"] and data["next_offset"] is None and data["paging_hint"]


def test_tie_breakers_do_not_expose_unrequested_keys_or_override_sort():
    order = [{"field": "created_at", "dir": "desc"}]
    compiled = _compile(select=["code"], order_by=order)
    assert compiled.body["order_by"] == [*order, {"field": "id", "dir": "asc"}]
    assert compiled.body["select"] == ["code", "created_at", "id"]
    data = _output(compiled, "customers", TZ, [{"code": "C1", "id": "hidden-id"}], None, [])
    assert "hidden-id" not in data.model_dump_json() and "id" not in data.columns
    desc = [{"field": "id", "dir": "desc"}]
    assert _compile(select=["id"], order_by=desc).body["order_by"] == desc
    joined = _compile(dataset="user_roles", select=["role_id.code"])
    assert [item["field"] for item in joined.body["order_by"]] == ["user_id", "role_id"]
    assert _compile(select=["id", "a", "b", "c"],
                    order_by=[{"field": key, "dir": "desc"} for key in "abc"]).stable_order is False


def test_static_paging_keys_cover_queryable_datasets_but_yield_to_live_schema():
    for dataset in QUERYABLE_TABLES:
        compiled = _compile(dataset=dataset, select=["created_at"])
        assert compiled.stable_order and compiled.body["order_by"], dataset
    args = RawQuery(dataset="customers", mode="list", select=["code"])
    live = compile_raw(args, now=NOW, tz=TZ, known_columns=lambda _: ["code", "customer_type"])
    assert not live.stable_order and live.body["select"] == ["code"] and "order_by" not in live.body


def test_cached_output_uses_current_allowance_without_repeating_crm_requests():
    api = FakeCrmApi([
        {"rows": [{"code": "C1"}]}, {"rows": [{"count": 4}]}, {"rows": [{"count": 4}]},
    ])
    request = {"dataset": "customers", "mode": "list", "select": ["code"], "limit": 1}
    other = {"dataset": "customers", "mode": "aggregate", "metrics": ["count"]}
    provider = ScriptedToolProvider([
        calls(("q1", "crm_query", request)),
        calls(("q2", "crm_query", other), ("q3", "crm_query", request)),
        answer("xong"),
    ])
    state = _state()
    _run(agent_runner(provider, _tools(api, "log")), state)
    first, _, again = [json.loads(item["content"]) for item in tool_messages(provider.calls[2].messages)]
    assert len(api.bodies()) == 3
    assert first["crm_queries_left"] == 3 and "paging_hint" not in first
    assert again["crm_queries_left"] == 2 and again["paging_hint"]
    assert first["next_offset"] == again["next_offset"] == 1


def test_aggregate_groups_keep_global_totals_without_using_them_as_group_count():
    compiled = _compile(mode="aggregate", dimensions=["full_name"], metrics=["count"], limit=100,
                        order_by=[{"field": "count", "dir": "desc"}])
    groups = [{"full_name": f"Nhóm {i}", "count": 10} for i in range(45)]
    output = _output(compiled, "customers", TZ, groups, {"count": 450}, None)
    data = output.to_llm(450, _tokens)
    assert data["total"] is None and data["totals"] == {"count": 450}
    assert data["next_offset"] == len(data["rows"]) < 45 and data["has_more"]
    assert "pages_left" not in data and data["applied"]["order_by"] == ["count desc", "full_name asc"]
    scalar = _compile(mode="aggregate", metrics=["count"], limit=1)
    single = _output(scalar, "customers", TZ, [{"count": 450}], None, None)
    assert not single.has_more and query_memory(single).lookup.total is None


def test_fitting_algorithm_checks_whole_page_first_and_uses_logarithmic_probes():
    raw = _page(_rows(50, 12), total=50)
    sizes = []

    def count(text):
        sizes.append(len(text))
        return len(text)

    raw.output.to_llm(100_000, count)
    assert len(sizes) == 1
    sizes.clear()
    part = raw.output.to_llm(4000, count)
    assert 0 < part["returned"] < 50 and len(sizes) <= 7


def test_paging_hint_disappears_at_threshold_and_larger_prefix_can_fit():
    raw = _page([{"id": str(i)} for i in range(10)], total=10)
    sizes = {
        k: _tokens(json.dumps({**raw.output._page(k), **EXTRA}, ensure_ascii=False)) for k in range(1, 11)
    }
    assert sizes[3] < sizes[1]  # đủ 3 dòng thì không cần paging_hint
    for budget in range(min(sizes.values()), max(sizes.values()) + 1):
        message = raw.render_message(budget, _tokens, EXTRA)
        assert message.tokens <= budget
        assert message.visible.returned == max(k for k, size in sizes.items() if size <= budget)


def test_oversize_schema_keeps_typed_columns_or_actionable_overview():
    output = SchemaOutput(tables=[
        TableDescription(table=f"table_{i}", columns=[f"c{n}:text — " + "mô tả " * 20 for n in range(36)],
                         date_columns=[], relations=[], note="quy tắc")
        for i in range(4)
    ])
    outcome = ToolOutcome("s1", "crm_schema", output=output)
    compact = outcome.render_message(3000, _tokens, EXTRA)
    assert compact.truncated and not compact.too_large
    assert len(compact.visible.tables) == 4 and compact.visible.tables[0].columns[0] == "c0:text"
    assert compact.visible.tables[0].note == "quy tắc"
    overview = outcome.render_message(220, _tokens, EXTRA)
    assert not overview.too_large and not overview.visible.tables
    data = json.loads(overview.content)
    assert data["tables"][3]["column_count"] == 36 and "một bảng" in data["detail"]
    assert outcome.render_message(40, _tokens, EXTRA).too_large


def _run(runner, state):
    async def collect():
        return [part async for part in runner.run(state)]
    return asyncio.run(collect())


@pytest.mark.parametrize("budget", [190, 650])
def test_runner_memory_identifiers_progress_and_trace_use_delivery(budget):
    rows = [{"id": str(UUID(int=i + 1)), "notes": "Nội dung riêng " * 30} for i in range(15)]
    api = FakeCrmApi([{"rows": rows}, {"rows": [{"count": len(rows)}]}])
    request = {"dataset": "customers", "mode": "list", "select": ["id", "notes"]}
    provider = ScriptedToolProvider([calls(("q", "crm_query", request)), answer("xong")])
    runner = agent_runner(provider, _tools(api, "enforce"), tool_output_tokens=budget, max_tool_calls=2)
    trace = Trace("req-delivery")
    state = _state()
    with activate(trace):
        assert _run(runner, state) == ["xong"]
    [step] = [step for step in state.agent.steps if step.kind == "tool"]
    [tool] = [item for item in trace.spans if item.kind == "tool"]
    data = json.loads(tool_messages(provider.calls[1].messages)[0]["content"])
    ids = state.agent.tool_state(QueryTurnState).identifier_ids
    assert rows[-1]["id"] not in ids and "Nội dung riêng" not in str(tool.attributes)
    if budget == 190:
        assert step.status == tool.status == data["error"] == "tool_output_too_large"
        assert "detail" in data and "rows" not in data
        assert tool.attributes["visible_rows"] == 0 and tool.attributes["omitted_rows"] == 15
        assert trace.root.attributes["tool_errors"] == ["crm_query:tool_output_too_large"]
        assert not ids and not state.agent.memory and state.agent.final_reason == "budget"
    else:
        visible = [row["id"] for row in data["rows"]]
        assert len(visible) == tool.attributes["visible_rows"] < 10
        assert tool.attributes["fetched_rows"] == 15 and set(visible) == set(ids)
        assert [e.id for e in state.agent.memory[0].entities] == visible
        assert step.status == "ok" and state.agent.final_reason == "answered"


def test_omitted_document_source_cannot_be_cited_from_retrieval_trace():
    question = "Hướng dẫn lắp đặt F86"
    provider = ScriptedToolProvider(
        turns=[calls(ask("d", question)), answer("Trả lời [S1] [S2]")],
        analysis_outputs=[analysis_output(sub_query(question, "guide.installation", ["F86"]))],
    )
    chunks = FakeChunks({("technical_docs", ("F86",)): [
        chunk(1, vector=0.9, content="Nội dung. " * 500), chunk(2, vector=0.8),
    ]})
    state = crm_state(question)
    reply = _run(agent_runner(provider, docs_registry(provider, chunks), tool_output_tokens=620), state)
    assert "S2" in state.sources() and "S2" not in state.agent.source_texts
    assert state.agent.invalid_citations == ["S2"] and reply == ["Trả lời [S1]"]
    assert state.agent.memory[0].lookup.total == 1
    assert product_docs_plans(state.agent)[0].product_models == ["F86"]
