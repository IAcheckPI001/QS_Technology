"""Live only: 4 phiên × 3 lượt × 3 vòng. Đọc CRM, ghi Supabase origin=test, có phí LLM.

Từ backend: python evals/check_crm_pages.py --host <CRM host đã xác nhận> --run
Không in câu trả lời, định danh, filter, token truy cập hoặc nội dung CRM. Không dùng kết quả cũ.
"""
import argparse
import asyncio
import html
import json
import logging
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
from pydantic import Field, SecretStr
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crm_ground_truth as gt
import run_crm_model_compare as cm
from app.core.config import Settings, settings
from app.db.models.history import ChatHistory
from app.db.models.session import ChatSession
from app.db.session import AsyncSessionFactory
from app.main import app, fastapi_app, lifespan
from app.util.token_counter import count_tokens


class LiveSettings(Settings):
    token: SecretStr = Field(alias="CRM_EVAL_ACCESS_TOKEN")


class Meter(cm.TurnMeter):
    def reset(self):
        super().reset()
        self.history_messages = 0

    async def chat_complete_tools(self, messages, tools, **options):
        if not self.steps:
            self.history_messages = len(messages) - 2
        return await super().chat_complete_tools(messages, tools, **options)


async def reference(client, token, unassigned):
    filters = [gt.NOT_SPAM]
    if unassigned:
        filters.append(gt.flt("assigned_sales_id", "is_null"))
    columns = ["id", "code", "full_name", "phone", "email", "created_at", "company_name", "source",
               "main_phone", "website", "assigned_sales_id.username", "updated_at"]
    body = gt.lst("customers", columns, filters, order=[
        {"field": "created_at", "dir": "desc"}, {"field": "id", "dir": "asc"},
    ])
    result = await client.query(body, token)
    count = await client.query(gt.agg("customers", filters=filters), token)
    return result.rows, int(count.rows[0]["count"])


def cells(line):
    # Tách bảng GFM độc lập với renderer.
    parts = re.split(r"(?<!\\)\|", line.strip()[1:-1])
    return [html.unescape(re.sub(r"\\([\\|`*~\[\]<>_])", r"\1", part.strip())) for part in parts]


def grade_table(answer, payload, saved, ref, total, offset, target):
    rows = [cells(line) for line in answer.splitlines() if line.startswith("| ")]
    rows = rows[2:]
    columns = payload.get("columns", [])
    n = len(rows)
    checks = {}
    if not n or "code" not in columns or any(len(r) != len(columns)+1 for r in rows):
        return {"table": False}
    expected = ref[offset:offset+n]
    end = offset + n
    checks["rank"] = [r[0] for r in rows] == [str(i) for i in range(offset+1, end+1)]
    checks["codes"] = [r[1+columns.index("code")] for r in rows] == [r["code"] for r in expected]
    checks["count"] = n == payload.get("visible_rows") == saved.get("displayed_rows") and total == payload.get("total")
    checks["position"] = offset == saved.get("offset") == payload.get("applied", {}).get("offset")
    next_offset = end if end < min(target, total) else None
    checks["cursor"] = saved.get("next_offset") == payload.get("next_offset") == next_offset
    checks["target"] = saved.get("target") == target and end <= target
    checked = 0
    for key in ("code", "full_name", "phone", "main_phone", "email", "company_name", "source", "website",
                "assigned_sales_id.username", "created_at", "updated_at"):
        if key not in columns:
            continue
        index = columns.index(key) + 1
        for row, raw in zip(rows, expected):
            value = raw[key.replace(".", "__")]
            if key in ("created_at", "updated_at") and value:
                moment = datetime.fromisoformat(str(value))
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=UTC)
                value = moment.astimezone(ZoneInfo(settings.crm_report_timezone)).isoformat(timespec="minutes")
            value = str(value).strip() if value not in ("", None) else "—"
            checked += 1
            if row[index] != value:
                checks[key] = False
    return dict(checks, checked=checked, displayed=n)


async def turn(web, meter, audit, actor, session, text, index):
    meter.reset()
    audit.take()
    body = {"user_id": actor, "crm_access_token": TOKEN, "message": {"text": text}}
    if session:
        body["session_id"] = session
    started = perf_counter()
    res = await web.post("/workspace/flow-tests/crm", json=body)
    sec = round(perf_counter() - started, 3)
    res.raise_for_status()
    events = [(part.splitlines()[0][7:], json.loads(part.splitlines()[1][6:]))
              for part in res.text.split("\n\n") if part.startswith("event: ")]
    answer = "".join(v["text"] for e, v in events if e == "delta")
    done = [v for e, v in events if e == "done"]
    if len(done) != 1 or any(e == "error" for e, _ in events):
        raise RuntimeError("SSE")
    sid = done[0]["session_id"]
    if session and sid != session:
        raise RuntimeError("session")
    async with AsyncSessionFactory() as db:
        history = (await db.scalars(select(ChatHistory).where(
            ChatHistory.session_id == UUID(sid), ChatHistory.origin == "test",
        ).order_by(ChatHistory.created_at))).all()
        lease = await db.scalar(select(ChatSession.turn_lease_until).where(ChatSession.id == UUID(sid)))
    h = history[-1]
    state = h.conversation_state or {}
    facts = state.get("facts", {})
    page = state.get("crm_page") or {}
    sent = audit.take()
    tools = [m["content"] for m in meter.last_messages if m["role"] == "tool"]
    lists = [v for t in tools if (v := json.loads(t)).get("applied", {}).get("mode") == "list"]
    payload = lists[-1] if lists else {}
    stats = dict(sec=sec, calls=meter.steps, inp=meter.input_tokens, cache=meter.cached_tokens,
                 out=meter.output_tokens, cost=float(h.cost_usd) if h.cost_usd is not None else None,
                 history=len(history) == index and str(h.id) == done[0]["history_id"] and h.query_origin == text
                 and h.answer == answer and h.status == "completed" and lease is None,
                 context=meter.history_messages, facts=len(facts.get("entities", [])), attempts=len(sent),
                 errors=sum(q.get("outcome") not in ("ok", "empty") for q in sent),
                 sent_offsets=[q["body"].get("offset", 0) for q in sent
                               if q.get("phase") == "sent" and (q.get("body") or {}).get("select")],
                 cols=max([len((q.get("body") or {}).get("select", [])) for q in sent], default=0),
                 tokens=max([count_tokens(t, settings.effective_agent_model) for t in tools], default=0),
                 fetched=payload.get("fetched_rows"), offset=page.get("offset"), cursor=page.get("next_offset"))
    return sid, answer, payload, page, stats


async def run(args):
    cases = json.loads(Path(__file__).with_name("crm_page_cases.json").read_text(encoding="utf8"))
    settings.crm_pagination_guard = "enforce"
    settings.crm_deterministic_tables = True
    settings.crm_query_audit_log = True
    settings.crm_query_audit_file = ""
    audit = cm.ev.AuditCollector()
    logger = logging.getLogger(cm.ev.AUDIT_LOGGER)
    logger.handlers = [audit]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    crm = gt.CrmReportClient(settings.crm_api_base_url, timeout_s=settings.crm_api_timeout_s)
    actor = "crm-test-" + uuid4().hex[:12]
    failures = []
    try:
        async with lifespan(fastapi_app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test",
        ) as web:
            runner = fastapi_app.state.chatbot_agent_runner
            meter = Meter(runner._provider)
            runner._provider = meter
            for rep in range(1, args.rounds+1):
                for group in args.groups:
                    sid, offset, last = None, 0, []
                    refs = {flag: await reference(crm, TOKEN, flag) for flag in ([False, True] if group == "C" else [False])}
                    for i, text in enumerate(cases[group], 1):
                        ref, total = refs[group == "C" and i == 2]
                        sid, answer, tool, page, data = await turn(web, meter, audit, actor, sid, text, i)
                        if (group == "A" and i == 3) or (group == "D" and i > 1):
                            row = last[0 if i == 2 else -1] if last else {}
                            data["name"] = bool(row.get("full_name") and row["full_name"] in answer)
                            data["code"] = bool(row.get("code") and row["code"] in answer)
                            if group == "D":
                                data["phone"] = bool(row.get("phone") and row["phone"] in answer)
                            data["local"] = data["calls"] == data["attempts"] == 0
                        elif offset >= min(50, total) and group == "B":
                            data["ended"] = not tool and "đã" in answer.lower()
                        else:
                            if group == "C":
                                offset = 0
                            check = grade_table(answer, tool, page, ref, total, offset, 50 if group in "AB" else 10)
                            cols = set(tool.get("columns", []))
                            check["no_helper"] = "id" not in cols
                            check["identity"] = {"code", "full_name"} <= cols
                            check["sent_offset"] = data["sent_offsets"] == [offset]
                            if group == "D":
                                check["contact"] = {"email", "phone", "full_name", "code"} <= cols
                            if group == "B":
                                check["all_fields"] = {"code", "full_name", "phone", "email", "created_at", "updated_at",
                                                       "company_name", "source", "main_phone", "website",
                                                       "assigned_sales_id.username"} <= cols
                            data["fields"] = check.pop("checked", 0)
                            data["n"] = check.pop("displayed", 0)
                            data["bad"] = [k for k, v in check.items() if not v]
                            last = ref[offset:offset + data["n"]]
                            offset += data["n"]
                        case = f"{rep}{group}{i}"
                        if data.get("bad") or any(value is False for value in data.values()) or data["errors"]:
                            failures.append(case)
                        print(json.dumps(dict(case=case, **data)), flush=True)
                    stable = [ref == await reference(crm, TOKEN, flag) for flag, ref in refs.items()]
                    print(json.dumps(dict(unit=f"{rep}{group}", stable=all(stable))), flush=True)
                    if not all(stable):
                        failures.append(f"{rep}{group}")
    finally:
        await crm.aclose()
    if failures:
        print(json.dumps(dict(failed=failures)))
        sys.exit(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--groups", nargs="+", choices=list("ABCD"), default=list("ABCD"))
    parser.add_argument("--rounds", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    logging.getLogger().handlers = [logging.NullHandler()]
    logging.getLogger().setLevel(logging.CRITICAL)
    try:
        url = urlsplit(settings.crm_api_base_url)
        TOKEN = LiveSettings().token.get_secret_value().strip()
        if not (TOKEN and url.scheme == "https" and url.hostname == args.host and settings.flow_test_enabled
                and settings.crm_report_enabled and settings.agent_provider == "openai" and settings.openai_api_key):
            raise RuntimeError("preflight")
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(run(args))
    except Exception as exc:
        print("Stopped:", type(exc).__name__, "line", __import__("traceback").extract_tb(exc.__traceback__)[-1].lineno)
        sys.exit(1)
