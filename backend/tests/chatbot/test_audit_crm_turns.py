"""`scripts/audit_crm_turns.py`: tầng 1 (quy trình) và tầng 2 (trung thực) bằng dữ liệu giả. Không cần DB hay CRM."""

import asyncio
import importlib.util
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("audit_crm_turns", ROOT / "scripts" / "audit_crm_turns.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit = _load()
NO_PROBLEMS = lambda dataset, paths: []          # noqa: E731


def _trace(outcomes, *, final_reason="answered", tool_calls=None, extra_root=None, queries=()):
    spans = [
        {"span_id": "r", "parent_id": None, "name": "chat",
         "attributes": {"crm_query_outcomes": outcomes, **(extra_root or {})}},
        {"span_id": "a", "parent_id": "r", "name": "agent.run",
         "attributes": {"final_reason": final_reason, "tool_calls": len(outcomes) if tool_calls is None else tool_calls}},
        *[{"span_id": f"q{i}", "parent_id": "a", "name": "tool.crm_query", "attributes": q} for i, q in enumerate(queries)],
    ]
    return {"spans": spans}


def _turn(trace, **fields):
    return {"id": "11111111-aaaa", "created_at": datetime(2026, 11, 27, 9, 0), "status": "completed",
            "trace": trace, "trace_outcome": "ok", "question": "q", "answer": "a", **fields}


# --- đọc audit log ----------------------------------------------------------

def test_audit_log_lines_with_logger_prefix_are_read_and_grouped_by_request(tmp_path):
    lines = [
        "2026-11-27 09:00:01 INFO app.crm_query.audit " + json.dumps({"request_id": "r1", "attempt": 2, "phase": "sent", "outcome": "ok"}),
        json.dumps({"request_id": "r1", "attempt": 1, "phase": "rejected", "outcome": "rejected"}),
        "dòng không phải JSON",
        json.dumps({"unrelated": 1}),
    ]
    path = tmp_path / "audit.log"
    path.write_text("\n".join(lines), encoding="utf-8")

    records = audit.load_audit(path)

    assert list(records) == ["r1"]
    assert [r["attempt"] for r in records["r1"]] == [1, 2]


# --- file audit (CRM_QUERY_AUDIT_FILE) ----------------------------------------

def _audit_logger(name):
    import logging

    logger = logging.getLogger(name)
    logger.propagate = False
    logger.handlers.clear()
    return logger


def test_audit_file_gets_one_json_line_per_record_and_is_readable_by_the_script(tmp_path):
    from app.modules.chatbot.reporting.raw.audit import QueryAudit

    path, logger = tmp_path / "sub" / "audit.jsonl", _audit_logger("test.audit.file")
    first, second = QueryAudit(True, logger, path), QueryAudit(True, logger, path)   # cùng file: không nhân đôi dòng
    first.record(request_id="r1", tool_call_id="t", attempt=1, phase="sent", outcome="ok", returned=2)
    second.record(request_id="r1", tool_call_id="t", attempt=2, phase="sent", outcome="empty")

    lines = path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["attempt"] for line in lines] == [1, 2]
    assert [r["attempt"] for r in audit.load_audit(path)["r1"]] == [1, 2]


def test_audit_file_is_not_created_when_audit_is_off_or_path_is_empty(tmp_path):
    from app.modules.chatbot.reporting.raw.audit import QueryAudit, audit_file_path

    off = tmp_path / "off.jsonl"
    QueryAudit(False, _audit_logger("test.audit.off"), off).record(request_id="r", tool_call_id="t", attempt=1,
                                                                  phase="sent", outcome="ok")
    assert not off.exists()
    assert audit_file_path("") is None and audit_file_path("   ") is None
    assert audit_file_path(str(off)) == off
    assert audit_file_path("data/x.jsonl").parts[-2:] == ("data", "x.jsonl")


def test_unwritable_audit_file_does_not_break_startup(tmp_path):
    from app.modules.chatbot.reporting.raw.audit import QueryAudit

    blocker = tmp_path / "file"
    blocker.write_text("x")
    audit_obj = QueryAudit(True, _audit_logger("test.audit.bad"), blocker / "audit.jsonl")   # thư mục cha là file
    audit_obj.record(request_id="r", tool_call_id="t", attempt=1, phase="sent", outcome="ok")   # không ném lỗi


# --- tầng 1 -----------------------------------------------------------------

def test_attempts_report_which_errors_were_followed_by_a_working_query():
    assert audit.classify_attempts(["rejected", "ok"]) == {
        "attempts": 2, "bad": 1, "recovered": 1, "unrecovered_tail": False, "empty": 0}
    tail = audit.classify_attempts(["ok", "crm_invalid"])
    assert tail["unrecovered_tail"] and tail["recovered"] == 0


def test_clean_turn_has_no_flags_and_needs_no_review():
    result = audit.tier1(_turn(_trace(["ok"])), [], NO_PROBLEMS)
    assert result["flags"] == [] and not result["can_nguoi_xem"]


def test_recovered_error_turn_is_flagged_for_review_but_not_as_unrecovered():
    trace = _trace(["rejected", "ok"], extra_root={"forced_repair": ["tool_invalid_args"]})
    result = audit.tier1(_turn(trace), [], NO_PROBLEMS)
    assert result["recovered"] == 1 and "ep_sua_tham_so" in result["flags"]
    assert "ket_thuc_o_loi_query" not in result["flags"] and result["can_nguoi_xem"]


def test_turn_that_stops_early_or_ends_on_error_is_flagged():
    trace = _trace(["crm_invalid", "crm_invalid"], final_reason="plateau")
    flags = audit.tier1(_turn(trace, trace_outcome="agent_error"), [], NO_PROBLEMS)["flags"]
    assert {"dung_plateau", "ket_thuc_o_loi_query", "request_agent_error"} <= set(flags)


def test_answer_without_any_tool_is_flagged():
    flags = audit.tier1(_turn(_trace([], tool_calls=0)), [], NO_PROBLEMS)["flags"]
    assert "tra_loi_khong_qua_tool" in flags


def test_turn_without_trace_cannot_be_checked():
    result = audit.tier1(_turn(None), [], NO_PROBLEMS)
    assert result["flags"] == ["khong_co_trace"] and result["can_nguoi_xem"]


def test_paths_come_from_audit_arguments_and_unknown_columns_are_reported():
    from app.modules.chatbot.reporting.raw.policy import static_column_type, static_relation
    from app.modules.chatbot.reporting.raw.schema_index import TABLES

    def checker(dataset, paths):
        return audit.path_problems(dataset, paths, static_relation, lambda t: TABLES[t].columns.keys(), static_column_type)

    record = {"attempt": 1, "phase": "sent", "outcome": "ok",
              "arguments": {"dataset": "customers", "select": ["code", "name"], "filters": [{"field": "assigned_sales_id.username"}]}}
    result = audit.tier1(_turn(_trace(["ok"])), [record], checker)

    [issue] = result["path_issues"]
    assert "customers has no column name" in issue["problems"][0]
    assert "query_chay_duoc_nhung_duong_dan_khong_hop_le" in result["flags"]
    assert audit.query_paths(record["arguments"]) == ["code", "name", "assigned_sales_id.username"]


def test_paths_fall_back_to_span_attributes_when_no_audit():
    shape = {"dataset": "customers", "select": ["code"], "filters": ["assigned_sales_id.username contains"],
             "metrics": ["count_distinct:case_id.product_item_id.customer_id"]}
    assert audit.query_paths(shape) == ["code", "case_id.product_item_id.customer_id", "assigned_sales_id.username"]


# --- tầng 2 -----------------------------------------------------------------

def test_numbers_ignore_thousand_separators_and_dates():
    assert audit.numbers_in("Có 1.234 khách, ngày 2026-11-20, giá 3,5 triệu") == {"1234", "3.5"}


def test_numbers_missing_from_the_data_are_reported():
    rows = [{"code": "C000612", "n": 18}]
    stray = audit.unsupported_numbers("Có 18 khách, mã C000612, tổng 25 dòng, hạng 1", "Cho tôi danh sách", rows, [18, 1])
    assert stray == ["25"]
    # số trong câu hỏi và số nhỏ (0–9) không bị coi là lạ
    assert audit.unsupported_numbers("Top 5 trong tháng 11", "top 5 tháng 11", [], []) == []


def test_count_comparison_separates_match_from_drift():
    assert audit.compare_counts({"returned": 5, "total": 18}, {"returned": 5, "total": 18}) == "khop"
    assert audit.compare_counts({"returned": 5, "total": 18}, {"returned": 5, "total": 19}) == "lech"
    assert audit.compare_counts({}, {"returned": 1}) == "khong_so_sanh_duoc"


class _FakeClient:
    def __init__(self, rows, total=None):
        self.rows, self.total, self.bodies = rows, total, []

    async def query(self, body, token, *, on_invalid="contract"):
        self.bodies.append(body)
        if body.get("metrics") == ["count"]:
            return SimpleNamespace(rows=[{"count": self.total}], totals=None)
        return SimpleNamespace(rows=self.rows, totals=None)


def _sent(returned, total):
    return {"phase": "sent", "outcome": "ok", "attempt": 1, "returned": returned, "total": total,
            "body": {"dataset": "customers", "select": ["code"], "limit": 20},
            "count_body": {"dataset": "customers", "metrics": ["count"]}}


def test_tier2_reruns_sent_bodies_and_flags_numbers_not_in_data():
    client = _FakeClient([{"code": "C000612"}, {"code": "C000611"}], total=2)
    turn = _turn(None, question="liệt kê khách", answer="Có 2 khách (C000612, C000611) và 40 phiếu")

    result = asyncio.run(audit.tier2(turn, [_sent(2, 2)], client, "token", None))

    assert result["chay"] and result["so_sanh"][0]["ket_qua"] == "khop"
    assert result["so_la"] == ["40"] and "so_trong_tra_loi_khong_co_trong_du_lieu" in result["flags"]
    assert [b.get("metrics") for b in client.bodies] == [None, ["count"]]


def test_tier2_flags_changed_row_counts_and_explains_why_it_did_not_run():
    drift = asyncio.run(audit.tier2(_turn(None), [_sent(2, 2)], _FakeClient([{"code": "x"}], total=1), "token", None))
    assert "chay_lai_lech_so_dong" in drift["flags"]

    assert asyncio.run(audit.tier2(_turn(None), [], None, None, None)) == {"chay": False, "ly_do": "khong_co_audit"}
    assert asyncio.run(audit.tier2(_turn(None), [_sent(1, 1)], None, None, None))["ly_do"] == "khong_co_token"


def test_report_has_no_question_answer_or_row_values():
    results = [audit.audit_turn(_turn(_trace(["ok"]), question="SECRET-Q", answer="SECRET-A"), [], NO_PROBLEMS, None, None, None)]
    text = audit.render_markdown(results) + json.dumps(results, default=str)
    assert "SECRET" not in text and "Tầng 3" in audit.render_markdown(results)
