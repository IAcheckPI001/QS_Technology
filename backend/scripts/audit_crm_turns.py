"""Kiểm lượt chat kênh CRM: tầng 1 (quy trình) và tầng 2 (trung thực). Chỉ đọc; không ghi gì vào DB hay CRM.

Tầng 1, từ `chat_traces` (và audit log nếu có): lượt có đi đúng hướng không: kết quả request, `final_reason`, chuỗi
outcome của `crm_query`, lỗi nào được sửa và sửa xong có chạy được không, mọi đường dẫn (bảng/cột/khoá ngoại) có hợp lệ
theo schema không, trả lời không qua tool.
Tầng 2, cần audit log (`CRM_QUERY_AUDIT_LOG`) và token CRM: chạy lại đúng body query đã gửi, so `returned`/`total` với
lần gốc; so các con số trong câu trả lời với dữ liệu chạy lại.
KHÔNG có tầng 3: script không biết query có thật sự trả lời đúng câu hỏi (cần bộ câu vàng hoặc người xem). Lượt có dấu
hiệu rủi ro được gắn cờ `can_nguoi_xem`.

Báo cáo chỉ chứa mã lượt, tên bảng/cột, số đếm và cờ: không có câu hỏi, câu trả lời hay giá trị dòng dữ liệu.

Chạy từ `backend/` (token chỉ đọc từ biến môi trường, không in ra):
    $env:CRM_AUDIT_TOKEN = "<token>"
    .\\venv\\Scripts\\python.exe scripts\\audit_crm_turns.py --since 2026-11-27 --audit-log path\\audit.log
Không có `--audit-log` hoặc token thì chỉ chạy tầng 1 (tầng 2 ghi "không chạy" và nêu lý do).
Kết quả: `data/crm_audit/crm_turns_<giờ>.json` và `.md`. `data/` chưa nằm trong .gitignore (2026-11-27): không `git add` thư mục này.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUTPUT = ROOT.parent / "data" / "crm_audit"
BAD_OUTCOMES = frozenset({"invalid_args", "rejected", "crm_invalid", "crm_error"})
OK_OUTCOMES = frozenset({"ok", "empty"})
QUERY_SPAN = "tool.crm_query"

_NUMBER = re.compile(r"(?<![\w.])\d[\d.,]*\d|\d")
_DATE = re.compile(r"\b\d{1,4}[-/]\d{1,2}(?:[-/]\d{1,4})?\b")


# ---------------------------------------------------------------------------
# Đọc nguồn
# ---------------------------------------------------------------------------

def load_audit(path: Path) -> dict[str, list[dict[str, Any]]]:
    """request_id → bản ghi audit theo (attempt, phase). Dòng có tiền tố logger vẫn đọc được (lấy từ dấu `{` đầu)."""
    by_request: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        start = line.find("{")
        if start < 0:
            continue
        try:
            record = json.loads(line[start:])
        except ValueError:
            continue
        if isinstance(record, dict) and record.get("request_id") and "outcome" in record:
            by_request[str(record["request_id"])].append(record)
    for records in by_request.values():
        records.sort(key=lambda item: (item.get("attempt", 0), item.get("phase") != "sent"))
    return by_request


def root_attributes(trace: dict[str, Any]) -> dict[str, Any]:
    for span in trace.get("spans", []):
        if span.get("parent_id") is None:
            return span.get("attributes") or {}
    return {}


def spans_named(trace: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [span for span in trace.get("spans", []) if span.get("name") == name]


# ---------------------------------------------------------------------------
# Tầng 1
# ---------------------------------------------------------------------------

def query_paths(shape: dict[str, Any]) -> list[str]:
    """Đường dẫn cột từ `arguments` (audit) hoặc thuộc tính span (`select`, `dimensions`, `metrics`, `filters`)."""
    paths: list[str] = [*(shape.get("select") or []), *(shape.get("dimensions") or [])]
    paths += [m.split(":", 1)[1] for m in shape.get("metrics") or [] if isinstance(m, str) and ":" in m]
    for item in shape.get("filters") or []:
        field = item.get("field") if isinstance(item, dict) else str(item).rsplit(" ", 1)[0]
        if field:
            paths.append(field)
    if shape.get("date_range"):
        paths.append(shape["date_range"].get("field", ""))
    elif shape.get("date_field"):
        paths.append(shape["date_field"])
    return list(dict.fromkeys(path for path in paths if path))


def path_problems(dataset: str, paths: list[str], relation_target, known_columns, column_type) -> list[str]:
    """Lỗi của đường dẫn theo cùng luật với `compile_raw`: bảng/cột bị chặn, khoá ngoại không biết, cột không tồn tại."""
    from app.modules.chatbot.reporting.raw.compile import unknown_column
    from app.modules.chatbot.reporting.raw.policy import PathError, check_path

    problems = []
    for path in paths:
        if (unknown := unknown_column(dataset, path, relation_target, column_type, known_columns)):
            problems.append(unknown)
            continue
        try:
            check_path(dataset, path, relation_target)
        except PathError as error:
            problems.append(str(error))
    return problems


def classify_attempts(outcomes: list[str]) -> dict[str, Any]:
    """`recovered`: mỗi lỗi sau đó có lần chạy được (ok/empty); `unrecovered_tail`: lượt kết thúc ở lỗi."""
    bad = [i for i, o in enumerate(outcomes) if o in BAD_OUTCOMES]
    recovered = [i for i in bad if any(o in OK_OUTCOMES for o in outcomes[i + 1:])]
    return {
        "attempts": len(outcomes), "bad": len(bad), "recovered": len(recovered),
        "unrecovered_tail": bool(outcomes) and outcomes[-1] in BAD_OUTCOMES,
        "empty": sum(o == "empty" for o in outcomes),
    }


def tier1(turn: dict[str, Any], audit: list[dict[str, Any]], checker) -> dict[str, Any]:
    """`turn`: status, trace (dict hoặc None). `checker(dataset, paths)` → danh sách lỗi đường dẫn."""
    flags: list[str] = []
    trace = turn.get("trace")
    if trace is None:
        return {"flags": ["khong_co_trace"], "can_nguoi_xem": True}
    root, run = root_attributes(trace), (spans_named(trace, "agent.run") or [{}])[0].get("attributes") or {}
    outcomes = list(root.get("crm_query_outcomes") or [s.get("attributes", {}).get("outcome") for s in spans_named(trace, QUERY_SPAN)])
    outcomes = [o for o in outcomes if o]
    attempts = classify_attempts(outcomes)
    final_reason = run.get("final_reason") or root.get("final_reason")
    if turn.get("trace_outcome") not in (None, "ok"):
        flags.append(f"request_{turn['trace_outcome']}")
    if final_reason not in (None, "answered"):
        flags.append(f"dung_{final_reason}")
    if run.get("llm_failures"):
        flags.append("llm_loi")
    if root.get("forced_repair"):
        flags.append("ep_sua_tham_so")
    if root.get("forced_tool_call"):
        flags.append("ep_goi_tool")
    if root.get("tool_errors"):
        flags.append("co_loi_tool")
    if attempts["unrecovered_tail"]:
        flags.append("ket_thuc_o_loi_query")
    if attempts["empty"]:
        flags.append("query_rong")
    if not outcomes and not run.get("tool_calls") and turn.get("status") == "completed":
        flags.append("tra_loi_khong_qua_tool")

    # Đường dẫn của từng lần gửi: ưu tiên audit (đủ cột), không có thì thuộc tính span.
    shapes = [(r.get("attempt"), r.get("arguments") or {}, r.get("outcome")) for r in audit if r.get("arguments")]
    if not shapes:
        shapes = [(s["attributes"].get("attempt"), s["attributes"], s["attributes"].get("outcome"))
                  for s in spans_named(trace, QUERY_SPAN) if s.get("attributes", {}).get("dataset")]
    path_issues = []
    for attempt, shape, outcome in shapes:
        problems = checker(shape.get("dataset", ""), query_paths(shape))
        if problems:
            path_issues.append({"attempt": attempt, "outcome": outcome, "problems": problems[:3]})
            # Lần chạy được mà đường dẫn lại không hợp lệ theo schema: schema lệch hoặc luật chặn khác nhau.
            if outcome in OK_OUTCOMES:
                flags.append("query_chay_duoc_nhung_duong_dan_khong_hop_le")
    return {
        "final_reason": final_reason, "outcomes": outcomes, **attempts,
        "datasets": sorted({str(s[1].get("dataset")) for s in shapes if s[1].get("dataset")}),
        "path_issues": path_issues, "flags": sorted(set(flags)),
        "can_nguoi_xem": bool(set(flags) - {"query_rong"} or attempts["bad"]),
    }


# ---------------------------------------------------------------------------
# Tầng 2
# ---------------------------------------------------------------------------

def numbers_in(text: str) -> set[str]:
    """Các số trong văn bản, bỏ dấu phân cách nghìn (1.234 / 1,234 → 1234) và phần ngày tháng."""
    cleaned = _DATE.sub(" ", text or "")
    out = set()
    for match in _NUMBER.findall(cleaned):
        out.add(re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", match).replace(",", "."))
    return out


def supported_numbers(rows: list[dict[str, Any]], extra: list[Any]) -> set[str]:
    """Số có mặt trong dữ liệu chạy lại: ô số, chữ số trong ô chuỗi (mã C000612), số dòng, `returned`, `total`."""
    found: set[str] = {str(n) for n in extra if n is not None}
    found.update(str(i) for i in range(1, len(rows) + 1))          # số thứ tự "khách thứ 2"
    for row in rows:
        for value in row.values():
            found |= numbers_in(str(value)) if value is not None else set()
    return found


def unsupported_numbers(answer: str, question: str, rows: list[dict[str, Any]], extra: list[Any]) -> list[str]:
    """Số trong câu trả lời không có trong dữ liệu chạy lại, không có trong câu hỏi, và không phải số nhỏ 0–9."""
    allowed = supported_numbers(rows, extra) | numbers_in(question)
    return sorted(n for n in numbers_in(answer) - allowed if not (n.isdigit() and int(n) <= 9))


def compare_counts(original: dict[str, Any], again: dict[str, Any]) -> str:
    """"khop", "lech" hoặc "khong_so_sanh_duoc" cho `returned`/`total`; dữ liệu CRM đổi theo thời gian nên lệch chưa phải lỗi."""
    pairs = [(original.get(k), again.get(k)) for k in ("returned", "total") if original.get(k) is not None]
    if not pairs:
        return "khong_so_sanh_duoc"
    return "khop" if all(a == b for a, b in pairs) else "lech"


async def rerun(client, token: str, record: dict[str, Any], tz) -> dict[str, Any]:
    """Chạy lại `body` (và `count_body`) của một bản ghi `sent`; trả returned/total/rows hoặc lỗi."""
    from app.modules.chatbot.providers.crm_api import CrmApiError
    from app.modules.chatbot.reporting.raw.compile import count_of

    try:
        page = await client.query(record["body"], token, on_invalid="invalid")
        total = None
        if record.get("count_body"):
            total = count_of((await client.query(record["count_body"], token, on_invalid="invalid")).rows)
    except CrmApiError as error:
        return {"error": error.code}
    limit = record["body"].get("limit")
    rows = page.rows[:limit] if limit else page.rows
    return {"returned": len(rows), "total": total, "rows": rows}


async def tier2(turn: dict[str, Any], audit: list[dict[str, Any]], client, token: str | None, tz) -> dict[str, Any]:
    sent = [r for r in audit if r.get("phase") == "sent" and r.get("outcome") in OK_OUTCOMES and r.get("body")]
    if not audit:
        return {"chay": False, "ly_do": "khong_co_audit"}
    if not token or client is None:
        return {"chay": False, "ly_do": "khong_co_token"}
    if not sent:
        return {"chay": False, "ly_do": "khong_co_query_da_gui"}
    comparisons, all_rows, extra = [], [], []
    for record in sent:
        again = await rerun(client, token, record, tz)
        if "error" in again:
            comparisons.append({"attempt": record.get("attempt"), "ket_qua": "loi_khi_chay_lai", "ma": again["error"]})
            continue
        all_rows += again["rows"]
        extra += [again["returned"], again["total"], record.get("returned"), record.get("total")]
        comparisons.append({
            "attempt": record.get("attempt"), "dataset": (record.get("body") or {}).get("dataset"),
            "ket_qua": compare_counts(record, again),
            "returned": [record.get("returned"), again["returned"]], "total": [record.get("total"), again["total"]],
        })
    flags = []
    if any(c["ket_qua"] == "lech" for c in comparisons):
        flags.append("chay_lai_lech_so_dong")
    if any(c["ket_qua"] == "loi_khi_chay_lai" for c in comparisons):
        flags.append("chay_lai_loi")
    answer, question = turn.get("answer") or "", turn.get("question") or ""
    stray = unsupported_numbers(answer, question, all_rows, extra) if turn.get("status") == "completed" else []
    if stray:
        flags.append("so_trong_tra_loi_khong_co_trong_du_lieu")
    return {"chay": True, "so_sanh": comparisons, "so_la": [n for n in stray if len(n) <= 7][:5],
            "so_la_tong": len(stray), "flags": flags}


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def audit_turn(turn: dict[str, Any], audit: list[dict[str, Any]], checker, client, token, tz) -> dict[str, Any]:
    t1 = tier1(turn, audit, checker)
    t2 = asyncio.run(tier2(turn, audit, client, token, tz)) if client is not None else {"chay": False, "ly_do": "khong_co_token"}
    flags = sorted(set(t1.get("flags", [])) | set(t2.get("flags", [])))
    return {
        "ma": str(turn["id"])[:8], "ngay": turn["created_at"].strftime("%Y-%m-%d %H:%M"), "request_id": turn.get("request_id"),
        "trang_thai": turn.get("status"), "tang1": t1, "tang2": t2, "flags": flags,
        "can_nguoi_xem": bool(t1.get("can_nguoi_xem") or t2.get("flags")),
    }


def render_markdown(results: list[dict[str, Any]]) -> str:
    total = len(results)
    review = sum(r["can_nguoi_xem"] for r in results)
    ran2 = sum(bool(r["tang2"].get("chay")) for r in results)
    lines = [f"# Kiểm lượt CRM ({datetime.now():%Y-%m-%d %H:%M})", "",
             f"- {total} lượt; {review} lượt cần người xem; tầng 2 chạy được ở {ran2} lượt.",
             "- Tầng 3 (query có trả lời đúng câu hỏi) KHÔNG nằm trong báo cáo này.", "",
             "| Mã | Ngày | Kết thúc | Chuỗi outcome | Bảng | Cờ |", "|---|---|---|---|---|---|"]
    for r in results:
        t1 = r["tang1"]
        lines.append(f"| {r['ma']} | {r['ngay']} | {t1.get('final_reason') or '-'} | {','.join(t1.get('outcomes', [])) or '-'} "
                     f"| {','.join(t1.get('datasets', [])) or '-'} | {', '.join(r['flags']) or '-'} |")
    counts: dict[str, int] = defaultdict(int)
    for r in results:
        for flag in r["flags"]:
            counts[flag] += 1
    if counts:
        lines += ["", "## Số lượt theo cờ", *[f"- {k}: {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])]]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Chạy thật
# ---------------------------------------------------------------------------

async def fetch_turns(since: str | None, limit: int, request_id: str | None) -> list[dict[str, Any]]:
    from sqlalchemy import text

    from app.db.engine import engine
    from app.db.session import AsyncSessionFactory

    where, params = ["h.channel = 'crm'"], {"limit": limit}
    if since:
        where.append("h.created_at >= :since")
        params["since"] = datetime.fromisoformat(since)
    if request_id:
        where.append("t.request_id = :rid")
        params["rid"] = request_id
    sql = ("select h.id, h.created_at, h.status, h.query_origin as question, h.answer, t.request_id, "
           "t.outcome as trace_outcome, t.trace from chat_history h left join chat_traces t on t.history_id = h.id "
           f"where {' and '.join(where)} order by h.created_at desc limit :limit")
    try:
        async with AsyncSessionFactory() as session:
            return [dict(r) for r in (await session.execute(text(sql), params)).mappings()]
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description="Kiểm lượt chat kênh CRM (tầng 1 và 2, chỉ đọc)")
    parser.add_argument("--since", default=None, help="chỉ lấy từ ngày này (YYYY-MM-DD)")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--request-id", default=None)
    parser.add_argument("--audit-log", default=None,
                        help="file chứa dòng JSON của logger app.crm_query.audit (mặc định: CRM_QUERY_AUDIT_FILE nếu tồn tại)")
    args = parser.parse_args(argv)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    from zoneinfo import ZoneInfo

    from app.core.config import settings
    from app.modules.chatbot.providers.crm_api import CrmReportClient
    from app.modules.chatbot.reporting.raw.audit import audit_file_path
    from app.modules.chatbot.reporting.raw.policy import static_column_type, static_relation
    from app.modules.chatbot.reporting.raw.schema import CrmSchemaCache, compact_type
    from app.modules.chatbot.reporting.raw.schema_index import TABLES

    token = os.environ.get("CRM_AUDIT_TOKEN") or None
    client = CrmReportClient(settings.crm_api_base_url, timeout_s=30.0) if token and settings.crm_api_base_url else None
    cache = CrmSchemaCache(client, ttl_s=3600) if client else None
    tz = ZoneInfo(settings.crm_report_timezone)

    async def warm(tables: set[str]) -> None:
        for name in tables:
            try:
                await cache.table(name, token)
            except Exception:    # noqa: BLE001
                pass

    turns = asyncio.run(fetch_turns(args.since, args.limit, args.request_id))
    audit_path = Path(args.audit_log) if args.audit_log else audit_file_path(settings.crm_query_audit_file)
    audit = load_audit(audit_path) if audit_path is not None and audit_path.exists() else {}
    if cache is not None:
        asyncio.run(warm({t for t in TABLES}))      # schema sống cho mọi bảng (chỉ đọc), kiểm đường dẫn theo CRM hiện tại

    def relation_target(table, column):
        live = cache.cached(table) if cache else None
        return live.relations.get(column) if live is not None and column in live.relations else static_relation(table, column)

    def column_type(table, column):
        live = cache.cached(table) if cache else None
        return compact_type(live.columns[column]) if live is not None and column in live.columns else static_column_type(table, column)

    def known_columns(table):
        live = cache.cached(table) if cache else None
        return live.columns.keys() if live is not None else (TABLES[table].columns.keys() if table in TABLES else None)

    def checker(dataset, paths):
        return path_problems(dataset, paths, relation_target, known_columns, column_type)

    results = [audit_turn(t, audit.get(str(t.get("request_id")), []), checker, client, token, tz) for t in turns]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
    (OUTPUT / f"crm_turns_{stamp}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (OUTPUT / f"crm_turns_{stamp}.md").write_text(render_markdown(results), encoding="utf-8")
    print(f"{len(results)} lượt, {sum(r['can_nguoi_xem'] for r in results)} lượt cần người xem; "
          f"tầng 2: {'có' if token and audit else 'không (thiếu token hoặc audit log)'} -> {OUTPUT / f'crm_turns_{stamp}.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
