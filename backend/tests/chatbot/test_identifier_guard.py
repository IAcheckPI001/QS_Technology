"""P4: nguồn gốc và loại định danh của filter `crm_query` (log trước, chặn sau).

Ba lỗi gốc (kiểm thật 2026-11-28): bịa UUID khách (1.3), tự suy username từ họ tên (1.5), lấy `support_cases.id`
làm `customers.id` (3.3).
"""

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.core.tracing import Trace, activate
from app.modules.chatbot.providers.crm_api import CrmReportClient
from app.modules.chatbot.reporting.raw import provenance
from app.modules.chatbot.reporting.raw.policy import static_column_type, static_relation
from app.modules.chatbot.reporting.raw.schema import CrmSchemaCache
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.security.principal import RequestContext
from app.modules.chatbot.schemas.system import (
    AgentRun,
    ConversationState,
    SessionEntity,
    SessionFacts,
    ToolCallRequest,
)
from app.modules.chatbot.schemas.system.raw_query import RawQuery
from app.modules.chatbot.stages.execution_stage import SourceAllocator
from app.modules.chatbot.tools import ToolContext, ToolRegistry, build_crm_query_tool
from app.modules.chatbot.tools.crm_query import IDENTITY_BLOCKED_NOTE, QueryTurnState, identity_final_note
from tests.chatbot.agent_fakes import ScriptedToolProvider, agent_runner, answer, calls, crm_state, echo_tool
from tests.chatbot.crm_fakes import NOW, TZ
from tests.chatbot.test_crm_query_tool import BASE_URL, TOKEN, FakeCrmApi

U1 = "11111111-1111-4111-8111-111111111111"      # id có nguồn
U2 = "22222222-2222-4222-8222-222222222222"
FAKE = "c1a7e7a7-3f3a-4f3a-9f3a-3f3a4f3a9f3a"    # UUID bịa (1.3)

REL, TYPE = static_relation, static_column_type


def _kind(dataset, path):
    return provenance.column_kind(dataset, path, REL, TYPE)


def _filters(*items):
    return [SimpleNamespace(field=field, op=op, value=value) for field, op, value in items]


def _check(dataset, filters, evidence):
    return provenance.check_filters(_filters(*filters), dataset, evidence, REL, TYPE)


def _evidence(*ids, usernames=()):
    evidence = provenance.Evidence()
    for value, kind in ids:
        evidence.add(value, kind)
    for name in usernames:
        evidence.add(name, provenance.USERNAME)
    return evidence


# ---------------------------------------------------------------- loại định danh của cột


def test_column_kind_follows_the_table_each_id_points_to():
    assert _kind("customers", "id") == "customers"
    assert _kind("customers", "assigned_sales_id") == "auth_users"          # khoá ngoại → bảng đích
    assert _kind("user_profiles", "user_id") == "auth_users"                # id tài khoản hợp lệ cho cột trỏ auth_users
    assert _kind("support_assignments", "case_id") == "support_cases"
    assert _kind("support_cases", "product_item_id.customer_id") == "customers"   # đoạn cuối của đường join
    assert _kind("support_waiting_messages", "assigned_to") == "auth_users"       # cột người không khoá ngoại
    assert _kind("customers", "assigned_sales_id.username") == provenance.USERNAME
    assert _kind("customers", "full_name") is None and _kind("customers", "code") is None


# ---------------------------------------------------------------- kiểm filter (hàm thuần)


def test_unsourced_uuid_and_username_are_flagged_and_sourced_ones_pass():
    evidence = _evidence((U1, "auth_users"), usernames=["hieu@qstcnc.com"])
    ok = _check("customers", [("assigned_sales_id", "eq", U1), ("assigned_sales_id.username", "eq", "HIEU@qstcnc.com")], evidence)
    assert ok == []                                                           # không phân biệt hoa thường

    [bad] = _check("contact_messages", [("customer_id", "eq", FAKE)], evidence)   # 1.3
    assert (bad.reason, bad.expected) == (provenance.UNSOURCED, "customers")
    [name] = _check("customers", [("assigned_sales_id.username", "eq", "nguyenngochieu")], evidence)   # 1.5
    assert name.reason == provenance.USERNAME_UNSOURCED


def test_value_from_another_kind_is_incompatible_but_user_id_fits_every_auth_users_column():
    evidence = _evidence((U1, "support_cases"), (U2, "auth_users"))
    [bad] = _check("customers", [("id", "eq", U1)], evidence)                  # 3.3
    assert (bad.reason, bad.expected, bad.seen) == (provenance.INCOMPATIBLE, "customers", ("support_cases",))
    assert _check("customers", [("assigned_sales_id", "eq", U2)], evidence) == []
    assert _check("support_cases", [("id", "eq", U1)], evidence) == []


def test_unknown_kinds_need_a_source_but_are_never_incompatible():
    evidence = _evidence((U1, provenance.UNKNOWN))
    assert _check("customers", [("id", "eq", U1)], evidence) == []              # nguồn không rõ loại (vd người dùng gõ)
    assert [v.reason for v in _check("customers", [("id", "eq", U2)], evidence)] == [provenance.UNSOURCED]
    # cột đích không rõ bảng (khoá ngoại chưa khai báo): chỉ cần có nguồn, không chặn vì không tương thích
    no_relation = lambda table, column: None      # noqa: E731
    uuid_type = lambda table, column: "uuid"      # noqa: E731
    flt = _filters(("assigned_sales_id", "eq", U1))
    assert provenance.column_kind("customers", "assigned_sales_id", no_relation, uuid_type) == provenance.UNKNOWN
    assert provenance.check_filters(flt, "customers", _evidence((U1, "support_cases")), no_relation, uuid_type) == []
    assert [v.reason for v in provenance.check_filters(flt, "customers", _evidence(), no_relation, uuid_type)] == [provenance.UNSOURCED]


def test_in_checks_each_element_and_reports_the_position_without_values():
    evidence = _evidence((U1, "customers"))
    violations = _check("customers", [("id", "in", [U1, FAKE, U2])], evidence)
    assert [(v.position, v.reason) for v in violations] == [(1, provenance.UNSOURCED), (2, provenance.UNSOURCED)]
    text = provenance.describe(violations)
    assert "value #2" in text and FAKE not in text and U2 not in text


def test_only_eq_and_in_on_identifier_columns_are_guarded():
    evidence = _evidence()
    assert _check("customers", [("id", "neq", FAKE), ("id", "not_in", [FAKE]), ("full_name", "contains", "x"),
                                ("code", "eq", "C000613"), ("assigned_sales_id", "is_null", None)], evidence) == []


# ---------------------------------------------------------------- bằng chứng từ output, facts, tin nhắn


def test_rows_evidence_takes_only_identifier_columns_with_their_kinds():
    rows = [{"id": U1, "full_name": f"ghi chú {U2}", "assigned_sales_id": U2, "assigned_sales_id.username": "an@qstcnc.com"}]
    evidence = provenance.rows_evidence(
        "customers", ["id", "full_name", "assigned_sales_id", "assigned_sales_id.username"], rows, REL, TYPE,
    )
    assert evidence.ids == {U1: {"customers"}, U2: {"auth_users"}}              # UUID trong ghi chú tự do không tính
    assert evidence.usernames == {"an@qstcnc.com"}


def _facts(owner="employee-1"):
    return SessionFacts(turn=1, owner=owner, entities=[
        SessionEntity(kind="person", table="auth_users", id=U2, keys={"username": "hieu@qstcnc.com"}, label="x", source_tool="crm_query"),
        SessionEntity(kind="customer", table="customers", id=U1, label="y", source_tool="crm_query"),
        SessionEntity(kind="record", table="support_cases", id=FAKE[:-1] + "0", label="z", source_tool="crm_query"),
    ])


def test_facts_evidence_uses_entity_kinds_and_drops_other_owners():
    evidence = provenance.facts_evidence(_facts(), "employee-1")
    assert evidence.ids[U2] == {"auth_users"} and evidence.ids[U1] == {"customers"}
    assert evidence.usernames == {"hieu@qstcnc.com"}
    assert provenance.facts_evidence(_facts("someone-else"), "employee-1").ids == {}


def test_text_evidence_takes_typed_uuids_and_emails_with_unknown_kind():
    evidence = provenance.text_evidence(f"khách {U1.upper()} do an@qstcnc.com phụ trách")
    assert evidence.ids == {U1: {provenance.UNKNOWN}} and evidence.usernames == {"an@qstcnc.com"}


# ---------------------------------------------------------------- tool crm_query với CRM giả


def _tools(api: FakeCrmApi, mode: str):
    client = CrmReportClient(BASE_URL, timeout_s=5, transport=httpx.MockTransport(api))
    cache = CrmSchemaCache(client, ttl_s=600, clock=lambda: 0.0)
    return ToolRegistry([build_crm_query_tool(client, cache, tz=TZ, identifier_guard=mode)])


def _state(text="Dữ liệu CRM", facts=None):
    state = crm_state(text)
    state.principal = state.principal.acting_for("employee-1", SecretStr(TOKEN))
    state.request_context = RequestContext(request_id="req-p4", channel=ChannelType.CRM, received_at=NOW)
    state.agent = AgentRun()
    if facts is not None:
        state.context.conversation.state = ConversationState(facts=facts)
    return state


def _run(registry, state, queries, trace=None):
    """Các crm_query tuần tự trong cùng một lượt; trả outcome từng call."""
    async def go():
        out = []
        for index, arguments in enumerate(queries, start=1):
            arguments = {"mode": "list" if arguments.get("select") else "aggregate", **arguments}
            context = ToolContext(parent_state=state, sources=SourceAllocator.for_state(state), tool_call_id=f"p{index}")
            call = ToolCallRequest(id=f"p{index}", name="crm_query", arguments_raw=json.dumps(arguments))
            out.append(await registry.invoke(call, context, allowed=registry.names, timeout_s=10))
            visible = registry.get(call.name).on_visible
            if visible and out[-1].ok:
                visible(state, call.id, out[-1].output)  # ca này gửi nguyên output
        return out

    if trace is None:
        return asyncio.run(go())
    with activate(trace):
        return asyncio.run(go())


LIST = ({"rows": [{"message": "m"}]}, {"rows": [{"count": 1}]})


def test_enforce_blocks_a_fabricated_customer_id_before_any_crm_call():                 # 1.3
    api = FakeCrmApi()
    [outcome] = _run(_tools(api, "enforce"), _state(), [
        {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": FAKE}]},
    ])

    assert outcome.error_code == "crm_identifier_unverified"
    assert "customer_id" in outcome.error_detail and FAKE not in outcome.error_detail
    assert api.bodies() == []                                                      # chưa gọi CRM


def test_enforce_blocks_an_invented_username_and_points_to_the_known_account():       # 1.5
    api = FakeCrmApi()
    [outcome] = _run(_tools(api, "enforce"), _state(facts=_facts()), [
        {"dataset": "customers", "metrics": ["count:id"],
         "filters": [{"field": "assigned_sales_id.username", "op": "eq", "value": "nguyenngochieu"}]},
    ])

    assert outcome.error_code == "crm_identifier_unverified" and api.bodies() == []
    assert "never derive a username" in outcome.error_detail and "session_state" in outcome.error_detail


def test_enforce_blocks_a_case_id_used_as_a_customer_id_even_though_it_has_a_real_source():   # 3.3
    api = FakeCrmApi([{"rows": [{"id": U1}]}, {"rows": [{"count": 1}]}])
    first, second = _run(_tools(api, "enforce"), _state(), [
        {"dataset": "support_cases", "select": ["id"]},
        {"dataset": "customers", "select": ["full_name"], "filters": [{"field": "id", "op": "eq", "value": U1}]},
    ])

    assert first.ok and second.error_code == "crm_identifier_unverified"
    assert "customers" in second.error_detail and "support_cases" in second.error_detail
    assert len(api.bodies()) == 2                                                  # chỉ query đầu (select + count)


def test_sourced_ids_pass_from_this_turn_facts_and_the_users_own_message():
    api = FakeCrmApi([
        {"rows": [{"user_id": U2}]}, {"rows": [{"count": 1}]},
        *LIST, *LIST, *LIST,
    ])
    state = _state(text=f"khách {FAKE} có tin gì", facts=_facts())
    results = _run(_tools(api, "enforce"), state, [
        {"dataset": "user_profiles", "select": ["user_id"], "filters": [{"field": "first_name", "op": "contains", "value": "Hiếu"}]},
        {"dataset": "customers", "select": ["full_name"], "filters": [{"field": "assigned_sales_id", "op": "eq", "value": U2}]},   # output cùng lượt
        {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": U1}]},     # facts
        {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": FAKE}]},   # người dùng gõ
    ])

    assert [item.ok for item in results] == [True, True, True, True], [item.error_detail for item in results]


def test_in_list_with_one_bad_element_blocks_the_whole_call_and_names_the_position():
    api = FakeCrmApi()
    [outcome] = _run(_tools(api, "enforce"), _state(facts=_facts()), [
        {"dataset": "customers", "select": ["full_name"], "filters": [{"field": "id", "op": "in", "value": [U1, FAKE]}]},
    ])

    assert outcome.error_code == "crm_identifier_unverified" and "value #2" in outcome.error_detail and api.bodies() == []


def test_log_mode_sends_the_query_and_records_only_metadata():
    api = FakeCrmApi([*LIST])
    trace = Trace("req-p4-log")
    [outcome] = _run(_tools(api, "log"), _state(), [
        {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": FAKE}]},
    ], trace=trace)

    assert outcome.ok and len(api.bodies()) == 2
    assert trace.root.attributes["crm_identifier_violations"] == ["customer_id:unsourced"]
    assert FAKE not in json.dumps(trace.to_dict(), ensure_ascii=False)


def test_off_mode_does_not_check_anything():
    api = FakeCrmApi([*LIST])
    trace = Trace("req-p4-off")
    [outcome] = _run(_tools(api, "off"), _state(), [
        {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": FAKE}]},
    ], trace=trace)

    assert outcome.ok and "crm_identifier_violations" not in trace.root.attributes


def test_blocked_state_survives_other_successful_queries_and_clears_when_the_same_filter_is_fixed():
    api = FakeCrmApi([{"rows": [{"id": U1}]}, {"rows": [{"count": 1}]}, *LIST])
    state = _state()
    blocked = {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": FAKE}]}
    other = {"dataset": "customers", "select": ["id"]}
    fixed = {"dataset": "contact_messages", "select": ["message"], "filters": [{"field": "customer_id", "op": "eq", "value": U1}]}
    registry = _tools(api, "enforce")

    _run(registry, state, [blocked, other])
    assert identity_final_note(state) == IDENTITY_BLOCKED_NOTE                      # query khác thành công, vẫn còn chặn
    _run(registry, state, [fixed])
    assert identity_final_note(state) is None                                       # cùng bảng và cột được tra lại hợp lệ


# ---------------------------------------------------------------- runner: nhắc điều chưa giải quyết của tool


def _noted_tool(note="LƯU Ý"):
    return replace(echo_tool(), final_note=lambda state: note)


def test_runner_reminds_once_before_accepting_an_answer_while_a_tool_has_something_unresolved():
    provider = ScriptedToolProvider([calls(("c1", "echo", {"text": "a"})), answer("Không có dữ liệu"), answer("Chưa xác định được khách")])
    state = crm_state()

    chunks = _collect(agent_runner(provider, ToolRegistry([_noted_tool()])), state)

    assert chunks == ["Chưa xác định được khách"]
    notes = [m["content"] for m in provider.calls[2].messages if m["role"] == "system"][1:]
    assert notes == ["LƯU Ý"]


def test_final_step_carries_the_tool_note_too():
    provider = ScriptedToolProvider([calls(("c1", "echo", {"text": "a"})), calls(("c2", "echo", {"text": "b"})), answer("xong")])
    state = crm_state()

    _collect(agent_runner(provider, ToolRegistry([_noted_tool()]), max_steps=2), state)

    assert "LƯU Ý" in [m["content"] for m in provider.calls[-1].messages if m["role"] == "system"]


def test_tool_without_note_changes_nothing():
    provider = ScriptedToolProvider([calls(("c1", "echo", {"text": "a"})), answer("xong")])
    state = crm_state()

    assert _collect(agent_runner(provider, ToolRegistry([echo_tool()])), state) == ["xong"]
    assert len(provider.calls) == 2


def _collect(runner, state):
    async def go():
        return [chunk async for chunk in runner.run(state)]

    return asyncio.run(go())


def test_raw_query_model_still_accepts_the_filters_used_here():
    RawQuery.model_validate({"dataset": "customers", "mode": "list", "select": ["id"],
                             "filters": [{"field": "id", "op": "in", "value": [U1, U2]}]})
