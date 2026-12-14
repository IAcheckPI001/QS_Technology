"""P0-02.1/2: không tin offset tự đoán hoặc nội dung bảng model chép lại."""
import json
from datetime import timedelta

import httpx
import pytest

from app.modules.chatbot.clarification.state_update import update_agent_conversation_state
from app.modules.chatbot.providers.crm_api import CrmReportClient
from app.modules.chatbot.reporting.raw.schema import CrmSchemaCache
from app.modules.chatbot.stages.context_loader import load_conversation_state
from app.modules.chatbot.tools import ToolRegistry, build_crm_query_tool
from tests.chatbot.agent_fakes import ScriptedToolProvider, agent_runner, answer, calls
from tests.chatbot.crm_fakes import TZ
from tests.chatbot.test_crm_query_tool import BASE_URL, FakeCrmApi
from tests.chatbot.test_identifier_guard import _state
from tests.chatbot.test_tool_delivery import _run

LIST = "Liệt kê 50 khách hàng mới nhất kèm đầy đủ thông tin"
NEXT = "Xem tiếp danh sách vừa rồi"
QUERY = dict(dataset="customers", mode="list", select=["code", "email", "created_at", "phone"],
             order_by=[dict(field="created_at", dir="desc")], limit=50)
ROWS = [dict(code=f"KH{i:03}", email=f"test+{i}@example.org", phone="0012345",
             created_at="2026-12-01 00:00:00", id=str(i)) for i in range(1, 51)]


def registry(api, guard="enforce", tables=True):
    client = CrmReportClient(BASE_URL, timeout_s=5, transport=httpx.MockTransport(api))
    return ToolRegistry([build_crm_query_tool(
        client, CrmSchemaCache(client, ttl_s=600), tz=TZ,
        pagination_guard=guard, deterministic_tables=tables,
    )])


def play(state, query, rows=ROWS, total=576, budget=900, **options):
    api = FakeCrmApi([{"rows": rows}, {"rows": [{"count": total}]}])
    provider = ScriptedToolProvider([calls(("q", "crm_query", query)), answer("Bảng sai fake@example.org")])
    runner = agent_runner(provider, registry(api, **options), tool_output_tokens=budget, max_steps=1)
    [reply] = _run(runner, state)
    saved = update_agent_conversation_state(state, [])
    bodies = [json.loads(r.content) for r in api.requests if r.method == "POST"]
    return reply, saved, bodies


def test_no_guess_from_text_without_cursor():
    _, _, bodies = play(_state(NEXT), dict(QUERY, offset=17))
    assert not bodies


@pytest.mark.parametrize("order", [[], QUERY["order_by"], [*QUERY["order_by"], dict(field="id", dir="asc")]])
def test_x06_x07_use_displayed_rows_and_exact_values(order):
    reply, saved, bodies = play(_state(LIST), QUERY)
    assert bodies[0]["order_by"][-1] == {"field": "id", "dir": "asc"}
    assert "fake@" not in reply and "test+1@example.org" in reply and "0012345" in reply
    page = saved.crm_page
    n = page.displayed_rows
    assert 0 < n < 50 and page.next_offset == n and page.target == 50
    assert reply.count("KH") == n and "example.org" not in saved.model_dump_json()
    state = _state(NEXT)
    state.context.conversation.state = load_conversation_state(saved.model_dump(mode="json"))[0]
    reply, after, bodies = play(state, dict(QUERY, offset=50, order_by=order), ROWS[n:])
    assert after.crm_page.columns == QUERY["select"]
    assert bodies[0]["offset"] == n
    assert bodies[0]["limit"] == 50 - n
    assert f"KH{n+1:03}" in reply and f"KH{n:03}" not in reply
    assert after.crm_page.next_offset == n + after.crm_page.displayed_rows


def resume(saved, text=NEXT):
    state = _state(text)
    state.context.conversation.state = saved
    return state


@pytest.mark.parametrize("kind", ["owner", "session", "token", "expired", "tampered", "future", "filter", "sort", "table"])
def test_reject_before_query_when_not_the_same_list(kind):
    from pydantic import SecretStr
    _, saved, _ = play(_state(LIST), QUERY)
    state = resume(saved)
    query = dict(QUERY, offset=17)
    if kind == "owner":
        state.principal = state.principal.acting_for("other", state.principal.crm_access_token)
    if kind == "session":
        state.input.session.session_id = "other"
    if kind == "token":
        state.principal = state.principal.acting_for("employee-1", SecretStr("rotated"))
    if kind in ("expired", "future"):
        state.request_context.received_at += timedelta(seconds=600 if kind == "expired" else -1)
    if kind == "tampered":
        saved.crm_page.next_offset = 111
    if kind == "table":
        query["dataset"] = "user_profiles"
    if kind == "sort":
        query["order_by"] = [dict(field="created_at", dir="asc")]
    if kind == "filter":
        query["filters"] = [dict(field="assigned_sales_id", op="is_null")]
    reply, after, bodies = play(state, query)
    assert not bodies and not after.crm_page and "fake@" not in reply


def test_drift_rejects_rows_when_count_changes():
    _, saved, _ = play(_state(LIST), QUERY)
    reply, after, bodies = play(resume(saved), QUERY, total=577)
    assert len(bodies) == 2 and not after.crm_page
    assert "KH001" not in reply and "fake@" not in reply


def test_complete_exactly_fifty_no_duplicates_or_extra_page():
    saved = None
    seen = []
    for _ in range(50):
        state = resume(saved) if saved else _state(LIST)
        reply, saved, bodies = play(state, QUERY, ROWS[len(seen):])
        assert bodies[0].get("offset", 0) == len(seen)
        assert bodies[0]["limit"] == 50 - len(seen)
        seen += [r["code"] for r in ROWS if r["code"] in reply]
        if saved.crm_page.status == "end":
            break
        assert saved.crm_page.next_offset == len(seen)
    assert seen == [r["code"] for r in ROWS]
    assert not saved.crm_page.next_offset
    assert not play(resume(saved), QUERY)[2]


def test_explicit_new_filter_starts_at_zero():
    _, saved, _ = play(_state(LIST), QUERY)
    state = resume(saved, "Liệt kê 3 khách hàng chưa có người phụ trách")
    query = dict(QUERY, filters=[dict(field="assigned_sales_id", op="is_null")])
    reply, after, bodies = play(state, query, rows=ROWS[:3])
    assert not bodies[0].get("offset") and bodies[0]["limit"] == 3
    assert after.crm_page.target == 3 and after.crm_page.status == "end"
    assert "KH003" in reply


@pytest.mark.parametrize("text,expected", [("Xem tiếp", True), ("tiếp đi", True), ("trang tiếp theo", True),
                                            ("xem tiep", True), ("tiếp tục", True),
                                            ("Người cuối cùng trong danh sách trước là ai?", False)])
def test_continuation(text, expected):
    from app.modules.chatbot.reporting.raw.paging import continuing
    assert continuing(text) is expected


def test_explicit_position_must_match_requested_page():
    assert play(_state("Liệt kê khách hàng trang 2"), dict(QUERY, offset=50))[2][0]["offset"] == 50
    assert not play(_state("Liệt kê khách hàng trang 2"), dict(QUERY, offset=100))[2]


@pytest.mark.parametrize("guard", ["log", "off"])
def test_disabled_and_observe_only_modes_do_not_modify_queries(guard):
    reply, saved, bodies = play(_state(NEXT), dict(QUERY, offset=17), guard=guard, tables=False)
    assert bodies[0]["offset"] == 17 and not saved.crm_page
    assert "fake@" in reply


def test_no_renderer_does_not_grant_offset():
    _, saved, _ = play(_state(LIST), QUERY, tables=False)
    assert not saved.crm_page
    assert not play(resume(saved), QUERY, tables=False)[2]


def test_corrupt_state_drops_only_page():
    _, saved, _ = play(_state(LIST), QUERY)
    data = saved.model_dump(mode="json")
    data["crm_page"]["version"] = 999
    clean, dropped = load_conversation_state(data)
    assert dropped == ["crm_page"] and clean.facts == saved.facts
    assert load_conversation_state({"facts": data["facts"]}) == (clean, [])


def test_filter_signature_is_private_and_normalizes_and_order():
    filters = [dict(field="full_name", op="contains", value="private-customer"),
               dict(field="assigned_sales_id", op="is_null")]
    _, saved, _ = play(_state(LIST), dict(QUERY, filters=filters))
    assert "private-customer" not in saved.model_dump_json()
    _, after, bodies = play(resume(saved), dict(QUERY, filters=filters[::-1]))
    assert bodies and after.crm_page.fingerprint == saved.crm_page.fingerprint
    filters[0]["value"] = "another"
    assert not play(resume(saved), dict(QUERY, filters=filters))[2]


def test_multiple_sources_do_not_publish_intermediate_table():
    api = FakeCrmApi([{"rows": ROWS}, {"rows": [{"count": 50}]},
                      {"rows": ROWS}, {"rows": [{"count": 50}]}])
    provider = ScriptedToolProvider([calls(("q1", "crm_query", QUERY)),
                                     calls(("q2", "crm_query", dict(QUERY, limit=10))),
                                     answer("[[CRM_TABLE]]")])
    state = _state(LIST)
    [reply] = _run(agent_runner(provider, registry(api)), state)
    assert "KH001" not in reply and "[[CRM_TABLE]]" not in reply and not state.agent.next_page


def test_parallel_page_attempts_only_one_read():
    _, saved, _ = play(_state(LIST), QUERY)
    state = resume(saved)
    api = FakeCrmApi([{"rows": ROWS}, {"rows": [{"count": 576}]}])
    provider = ScriptedToolProvider([calls(("a", "crm_query", QUERY), ("b", "crm_query", dict(QUERY, offset=45))),
                                     answer("[[CRM_TABLE]]")])
    _run(agent_runner(provider, registry(api), max_steps=1), state)
    assert len([r for r in api.requests if r.method == "POST"]) == 2


def test_no_hidden_id_in_table_or_facts():
    reply, saved, _ = play(_state(LIST), QUERY)
    assert all(e.id is None for e in saved.facts.entities)
    assert "| id |" not in reply
    assert saved.crm_page.columns == QUERY["select"]


@pytest.mark.parametrize("v,k,want", [
    ("a+b_test.00@example.org", "email", "a+b_test.00@example.org"), ("000100", "phone", "000100"),
    ("001", "code", "001"), (0, "qty", "0"), (None, "k", "—"), ("", "k", "—"),
    ("x|y\nz", "name", r"x\|y z"), ("<b>[S1]", "name", r"\<b\>\[S1\]"),
    ("a" * 299 + "…", "email", "(giá trị bị cắt)"),
    ("12345678901234567890.123", "money", "12345678901234567890.123"),
])
def test_renderer_cells(v, k, want):
    from app.modules.chatbot.reporting.raw.table import cell
    assert cell(v, k) == want


@pytest.mark.parametrize("which,index", [("đầu tiên", 0), ("cuối cùng", -1), ("thứ 2", 1)])
def test_recall_signed_table_only(which, index):
    from app.modules.chatbot.schemas.system.run_context import ConversationMessage
    answer_text, saved, _ = play(_state(LIST), QUERY, ROWS[:4], total=4, budget=3000)
    state = resume(saved, f"Người {which} trong danh sách vừa rồi là ai, mã và số điện thoại là gì?")
    msg = ConversationMessage(role="assistant", content=answer_text, message_id=f"{saved.crm_page.history_id}:assistant")
    state.context.conversation.history = [msg]
    for corrupt in (False, True):
        if corrupt:
            msg.content = answer_text + "x"
        model = ScriptedToolProvider([answer("fake@example.org")])
        [out] = _run(agent_runner(model, registry(FakeCrmApi())), state)
        assert not model.calls and not state.agent.memory
        assert state.agent.next_page == saved.crm_page
        if corrupt:
            assert "mở lại" in out and "KH" not in out
        else:
            assert ROWS[:4][index]["code"] in out and "0012345" in out
        assert "@" not in out


def test_more_than_one_step_no_leak_of_unrelated_results():
    query = dict(dataset="user_profiles", mode="list", select=["user_id", "first_name"])
    reply, saved, _ = play(_state(LIST), query, [dict(user_id="staff", first_name="secret")], total=1)
    assert "secret" not in reply and saved.crm_page is None


def test_auto_ordering_id_stays_hidden_even_when_model_selects_it():
    query = dict(QUERY, select=[*QUERY["select"], "id"],
                 order_by=[*QUERY["order_by"], dict(field="id", dir="asc")])
    reply, saved, bodies = play(_state(LIST + ", không hiện id"), query)
    assert "id" in bodies[0]["select"] and "id" not in saved.crm_page.columns and "| id |" not in reply
    assert all(not entity.id for entity in saved.facts.entities)
    assert play(resume(saved), query)[1].crm_page


def test_customer_contact_projection_matches_requested_fields():
    text = "Liệt kê 10 khách hàng với email và số điện thoại"
    query = dict(QUERY, select=["code", "main_email", "main_phone", "created_at"])
    reply, saved, bodies = play(_state(text), query, ROWS[:10])
    assert "phone" in bodies[0]["select"] and "email" in saved.crm_page.columns
    assert "test+1@example.org" in reply and "0012345" in reply


def test_cannot_answer_next_from_memory_only():
    _, saved, _ = play(_state(LIST), QUERY)
    state = resume(saved)
    api = FakeCrmApi([{"rows": ROWS}, {"rows": [{"count": 576}]}])
    provider = ScriptedToolProvider([answer("[[CRM_TABLE]]"), calls(("q", "crm_query", QUERY)), answer("[[CRM_TABLE]]")])
    [reply] = _run(agent_runner(provider, registry(api)), state)
    assert provider.calls[1].tool_choice == "required"
    assert state.agent.next_page.offset == saved.crm_page.next_offset
    assert "[[CRM_TABLE]]" not in reply


def test_expired_table_cannot_be_quoted_by_model():
    _, saved, _ = play(_state(LIST), QUERY)
    state = resume(saved, "Người cuối cùng trong danh sách trước là ai?")
    state.request_context.received_at += timedelta(seconds=600)
    model = ScriptedToolProvider([answer("fake@example.org")])
    [out] = _run(agent_runner(model, registry(FakeCrmApi())), state)
    assert not model.calls and not state.agent.next_page
    assert "mở lại" in out and "fake@" not in out


def test_key_alone_cannot_expose_hidden_column():
    _, saved, bodies = play(_state(LIST + ", không hiện id"), dict(QUERY, select=["id"], order_by=[]))
    assert not bodies and not saved.crm_page


def test_relative_date_stays_on_original_day():
    first = _state(LIST + " hôm nay")
    first.request_context.received_at = first.request_context.received_at.astimezone(TZ).replace(
        hour=23, minute=59, second=50)
    query = dict(QUERY, date_range=dict(field="created_at", preset="today"))
    _, saved, bodies = play(first, query)
    state = resume(saved)
    state.request_context.received_at = first.request_context.received_at + timedelta(seconds=20)
    _, after, sent = play(state, query)
    assert sent[0]["date_range"] == bodies[0]["date_range"]
    assert after.crm_page.started_at == saved.crm_page.started_at


def test_twelve_required_columns_without_key_cannot_advance():
    wide = dict(QUERY, select=[*QUERY["select"], "full_name", "main_phone", "updated_at", "company_name",
                               "website", "source", "address", "main_email"])
    state = _state(LIST)
    api = FakeCrmApi([{"rows": ROWS}, {"rows": [{"count": 576}]}])
    provider = ScriptedToolProvider([calls(("a", "crm_query", wide)), calls(("b", "crm_query", wide)),
                                     answer("[[CRM_TABLE]]")])
    [out] = _run(agent_runner(provider, registry(api)), state)
    assert len([r for r in api.requests if r.method == "POST"]) == 2
    assert state.agent.next_page.status == "unsafe_order" and state.agent.next_page.next_offset is None
    assert "giảm số cột" in out and "xem tiếp" not in out
