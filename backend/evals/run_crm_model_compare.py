"""So sánh model cho vòng lặp agent CRM theo từng lượt, có chuỗi hỏi tiếp (LC-21). Thủ công, không chạy trong CI.

Khác `compare_agent_models.py` (so theo case có kiểm tra tự động): ở đây mỗi lượt của mỗi phiên được ghi riêng
(câu trả lời đầy đủ, token, bước, độ trễ, chi phí, lý do dừng) để chấm đúng/sai với CRM gọi thẳng. Hỗ trợ cả
OpenAI và Claude. Dùng lại `MeteredProvider`, `OutcomeCollector` và các hàm dựng state của `run_crm_agent_eval.py`.

Dữ liệu: `crm_model_compare_cases.json` (43 câu cần chấm, 45 lượt chạy; xem `_doc` trong file).

Chạy từ thư mục backend. Cần OPENAI_API_KEY (stage phân tích và embedding của `product_docs_ask` luôn dùng OpenAI),
ANTHROPIC_API_KEY nếu có cấu hình Claude, CRM_REPORT_ENABLED=true, CRM_API_BASE_URL trong .env; token CRM chỉ qua
biến môi trường. File kết quả chứa dữ liệu CRM thật (tên khách, nhân viên): ghi vào `data/` (đã gitignore) hoặc
ngoài repo, không commit.

    $env:CRM_EVAL_ACCESS_TOKEN = "<token>"
    .\\venv\\Scripts\\python.exe -X utf8 evals\\run_crm_model_compare.py run `
        --config luna=openai:gpt-6-luna:responses:medium `
        --config sonnet=anthropic:claude-sonnet-5-5::medium `
        --out data\\model_compare\\run1.jsonl [--units s01 CD] [--reps 1] [--rep-start 1] [--dry-run]

Cấu hình là `nhãn=nhà cung cấp:model:api:effort` (api chỉ cho OpenAI; bỏ trống = chat_completions). Mỗi phiên chạy xen
kẽ các cấu hình để cùng thấy một ảnh chụp dữ liệu CRM. Tiến trình ghi theo phiên hoàn chỉnh nên chạy lại cùng
--out sẽ bỏ qua phiên đã xong. Chạy thêm vòng cho một cấu hình: `--config sonnet=... --rep-start 2 --reps 2`.

    ... sheet  --in run1.jsonl --out-csv sheet.csv --out-key sheet.key.json   # bảng chấm mù
    ... report --in run1.jsonl [--grades sheet.csv --key sheet.key.json] [--json report.json]

Bảng chấm: điền `reference` (số/đáp án từ CRM gọi thẳng) và `verdict` (dung | dung_so_co_van_de | lech | sai |
chua_xac_dinh); cột `blind_id` không lộ model, khoá ở file --out-key.
"""

import argparse
import asyncio
import csv
import json
import os
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import compare_agent_models as cmp  # noqa: E402
import run_crm_agent_eval as ev  # noqa: E402
from app.core.config import Settings, settings  # noqa: E402
from app.core.tracing import Trace, activate  # noqa: E402
from app.modules.chatbot.agent.runner import AgentError  # noqa: E402
from app.modules.chatbot.providers.anthropic import AnthropicProvider  # noqa: E402
from app.modules.chatbot.providers.openai import OpenAIProvider  # noqa: E402
from app.modules.chatbot.services.turn_usage import usage_from_trace  # noqa: E402

CASES = Path(__file__).with_name("crm_model_compare_cases.json")
EFFORTS = ("", "none", "minimal", "low", "medium", "high")
VERDICTS = ("dung", "dung_so_co_van_de", "lech", "sai", "chua_xac_dinh")
CORRECT = ("dung",)
LENIENT = ("dung", "dung_so_co_van_de")


# ---------------------------------------------------------------------------
# Cấu hình và dữ liệu (hàm thuần, có test)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ConfigSpec:
    label: str
    provider: str
    model: str
    api: str = ""
    effort: str = ""


def parse_config(text: str) -> ConfigSpec:
    """`nhãn=nhà cung cấp:model[:api[:effort]]`; sai dạng thì ValueError."""
    label, sep, rest = text.partition("=")
    parts = rest.split(":")
    if not sep or not label.strip() or not 2 <= len(parts) <= 4:
        raise ValueError(f"cấu hình sai dạng nhãn=nhà_cung_cấp:model[:api[:effort]]: {text!r}")
    provider, model, api, effort = (parts + ["", ""])[:4]
    if provider not in ("openai", "anthropic"):
        raise ValueError(f"{label}: nhà cung cấp phải là openai hoặc anthropic, không phải {provider!r}")
    if not model.strip():
        raise ValueError(f"{label}: thiếu model")
    if api not in ("", "chat_completions", "responses"):
        raise ValueError(f"{label}: api phải là chat_completions hoặc responses")
    if api and provider != "openai":
        raise ValueError(f"{label}: api chỉ áp dụng cho openai")
    if effort not in EFFORTS:
        raise ValueError(f"{label}: effort phải thuộc {EFFORTS[1:]}")
    return ConfigSpec(label.strip(), provider, model.strip(), api, effort)


def load_units(path: Path = CASES) -> list[dict[str, Any]]:
    units = json.loads(path.read_text(encoding="utf-8"))["units"]
    unit_ids: set[str] = set()
    turn_ids: set[str] = set()
    for unit in units:
        if unit["id"] in unit_ids:
            raise ValueError(f"trùng unit {unit['id']}")
        unit_ids.add(unit["id"])
        if not unit["turns"]:
            raise ValueError(f"unit {unit['id']} không có lượt")
        for turn in unit["turns"]:
            if turn["id"] in turn_ids:
                raise ValueError(f"trùng lượt {turn['id']}")
            turn_ids.add(turn["id"])
            if not turn["text"].strip():
                raise ValueError(f"lượt {turn['id']} rỗng")
            turn.setdefault("graded", True)
    return units


def select_units(units: list[dict[str, Any]], wanted: list[str]) -> list[dict[str, Any]]:
    if not wanted:
        return units
    missing = set(wanted) - {unit["id"] for unit in units}
    if missing:
        raise ValueError(f"không có unit {sorted(missing)}")
    return [unit for unit in units if unit["id"] in wanted]


def read_records(path: Path) -> list[dict[str, Any]]:
    """Bản ghi lượt của file JSONL; bỏ dòng manifest. Cùng (cấu hình, vòng, lượt) giữ bản ghi sau cùng
    (chạy lại phiên lỗi sẽ ghi đè bản cũ)."""
    latest: dict[tuple[str, int, str], dict[str, Any]] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if "_manifest" in item:
                continue
            latest[(item["config"], item["rep"], item["turn"])] = item
    return list(latest.values())


def completed_units(records: list[dict[str, Any]], units: list[dict[str, Any]]) -> set[tuple[str, int, str]]:
    """(cấu hình, vòng, unit) đã chạy đủ mọi lượt và không lỗi; phiên lỗi sẽ chạy lại khi tiếp tục."""
    size = {unit["id"]: len(unit["turns"]) for unit in units}
    seen: dict[tuple[str, int, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        seen[(record["config"], record["rep"], record["unit"])].append(record)
    return {
        key for key, rows in seen.items()
        if len(rows) == size.get(key[2]) and not any(row["error"] for row in rows)
    }


def split_costs(by_model: list[dict[str, Any]], model: str) -> tuple[float | None, float]:
    """(chi phí của model vòng lặp agent, chi phí các lời gọi khác: stage phân tích, embedding).
    Agent: None nếu model chưa có giá."""
    agent: float | None = 0.0
    other = 0.0
    for item in by_model:
        cost = item.get("cost_usd")
        if item["kind"] == "llm" and item["model"] == model:
            agent = None if cost is None or agent is None else agent + cost
        else:
            other += cost or 0.0
    return agent, other


# ---------------------------------------------------------------------------
# Chạy
# ---------------------------------------------------------------------------

class TurnMeter(cmp.MeteredProvider):
    """MeteredProvider, thêm token đọc cache."""

    def reset(self) -> None:
        super().reset()
        self.last_messages = []
        self.cached_tokens = 0

    async def chat_complete_tools(self, messages, tools, **options):
        turn = await super().chat_complete_tools(messages, tools, **options)
        self.cached_tokens += turn.usage.cached_input_tokens or 0
        return turn


def settings_for(args: argparse.Namespace, spec: ConfigSpec) -> Settings:
    """Cấu hình chung cho mọi nhãn; chỉ model, API và effort khác nhau. Không lấy giá trị AGENT_* của .env."""
    return settings.model_copy(update={
        "crm_query_audit_log": True,
        "crm_query_audit_file": "",   # audit chỉ giữ trong bộ nhớ: không ghi tệp có PII
        "agent_turn_input_budget": args.budget,
        "agent_llm_timeout_s": args.llm_timeout,
        "agent_turn_timeout_s": args.turn_timeout,
        "agent_max_completion_tokens": args.max_completion,
        "agent_provider": spec.provider,
        "agent_model": spec.model,
        "agent_openai_api": spec.api or "chat_completions",
        "agent_reasoning_effort": spec.effort,
    })


def build_provider(spec: ConfigSpec, run_settings: Settings):
    timeout = run_settings.agent_request_timeout_s
    effort = spec.effort or None
    if spec.provider == "anthropic":
        return AnthropicProvider(
            api_key=run_settings.anthropic_api_key, model=spec.model, reasoning_effort=effort,
            tool_call_timeout_s=timeout,
        )
    return OpenAIProvider(
        api_key=run_settings.openai_api_key, model=spec.model, embedding_model=run_settings.embedding_model,
        reasoning_effort=effort, tool_api=spec.api or "chat_completions", tool_call_timeout_s=timeout,
    )


def preflight(specs: list[ConfigSpec]) -> list[str]:
    problems = []
    if len({spec.label for spec in specs}) != len(specs):
        problems.append("nhãn cấu hình bị trùng")
    if not settings.openai_api_key:
        problems.append("thiếu OPENAI_API_KEY (stage phân tích và embedding của product_docs_ask)")
    if any(spec.provider == "anthropic" for spec in specs) and not settings.anthropic_api_key:
        problems.append("thiếu ANTHROPIC_API_KEY")
    if not settings.crm_report_enabled:
        problems.append("cần CRM_REPORT_ENABLED=true")
    if not os.environ.get("CRM_EVAL_ACCESS_TOKEN", "").strip():
        problems.append("thiếu biến môi trường CRM_EVAL_ACCESS_TOKEN (không có thì CRM trả crm_auth_failed và đợt chạy tốn tiền vô ích)")
    return problems


async def run_unit(
    unit: dict[str, Any], spec: ConfigSpec, rep: int, runner, meter: TurnMeter, audit: cmp.OutcomeCollector,
    run_settings: Settings,
) -> list[dict[str, Any]]:
    history: list[ev.ConversationMessage] = []
    conversation = ev.ConversationState()
    records: list[dict[str, Any]] = []
    aborted = False
    session_id = str(uuid4())
    for index, turn in enumerate(unit["turns"]):
        record: dict[str, Any] = {
            "config": spec.label, "rep": rep, "unit": unit["id"], "turn": turn["id"], "index": index,
            "text": turn["text"], "graded": turn["graded"], "model": spec.model,
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        if aborted:
            records.append({**record, "answer": "", "error": "chain_aborted", "final_reason": None})
            continue
        meter.reset()
        audit.outcomes, audit.reject_reasons = [], []
        audit.take()
        state = ev._state(turn["text"], history, conversation)
        state.input.session.session_id = session_id
        trace = Trace(request_id=f"cmp-{spec.label}-{rep}-{turn['id']}", started_at=time.perf_counter())
        started = time.perf_counter()
        answer, error = "", None
        try:
            with activate(trace):
                answer = "".join([part async for part in ev_run(runner, state)])
        except AgentError as exc:
            error = exc.code
        except Exception as exc:  # noqa: BLE001 - một lượt lỗi không dừng cả đợt đo
            error = f"{type(exc).__name__}: {str(exc)[:160]}"
        elapsed = time.perf_counter() - started
        usage = usage_from_trace(trace, run_settings.llm_price_overrides)
        agent_cost, other_cost = split_costs(usage.by_model, spec.model)
        result = ev._collect(meter, answer) if error is None else ev.TurnResult(answer="")
        outcomes = list(audit.outcomes)
        audit.take()
        records.append({
            **record,
            "answer": answer, "error": error,
            "final_reason": getattr(state.agent, "final_reason", None) if state.agent else None,
            "steps": meter.steps, "tools": result.tools,
            "input_tokens": meter.input_tokens, "output_tokens": meter.output_tokens,
            "cached_tokens": meter.cached_tokens, "reasoning_tokens": meter.reasoning_tokens,
            "latency_s": round(elapsed, 2),
            "cost_agent_usd": agent_cost, "cost_other_usd": round(other_cost, 8),
            "estimated_calls": usage.estimated_calls,
            "tool_errors": list(meter.tool_errors), "query_outcomes": outcomes,
            "reject_reasons": list(audit.reject_reasons),
        })
        label = f"{spec.label} r{rep} {unit['id']}/{turn['id']}"
        reason = error or record_reason(records[-1])
        print(f"  {label}: {reason} ({meter.steps} bước, {elapsed:.1f}s, vào {meter.input_tokens}, ra {meter.output_tokens})",
              flush=True)
        if error is not None:
            aborted = True
            continue
        conversation = ev.update_agent_conversation_state(state, [
            model for plan in ev.product_docs_plans(state.agent) for model in plan.product_models
        ])
        history += [
            ev.ConversationMessage(role="user", content=turn["text"], message_id=f"{state.input.message.message_id}:user"),
            ev.ConversationMessage(role="assistant", content=answer, message_id=f"{state.input.message.message_id}:assistant"),
        ]
    return records


def ev_run(runner, state):
    return runner.run(state)


def record_reason(record: dict[str, Any]) -> str:
    return str(record.get("final_reason") or "?")


def plan_order(units: list[dict[str, Any]], specs: list[ConfigSpec], reps: range) -> list[tuple[int, dict[str, Any], ConfigSpec]]:
    """Thứ tự chạy: vòng → unit → cấu hình, xoay vị trí cấu hình theo (vòng + unit) để không lệch theo thứ tự."""
    order = []
    for rep in reps:
        for index, unit in enumerate(units):
            shift = (rep + index) % len(specs)
            for spec in specs[shift:] + specs[:shift]:
                order.append((rep, unit, spec))
    return order


async def run_command(args: argparse.Namespace) -> int:
    try:
        specs = [parse_config(text) for text in args.config]
        units = select_units(load_units(Path(args.cases)), args.units)
        runs = {spec.label: settings_for(args, spec) for spec in specs}
        providers = {spec.label: build_provider(spec, runs[spec.label]) for spec in specs}
    except ValueError as error:
        print(f"Cấu hình không hợp lệ: {error}")
        return 2
    problems = preflight(specs)
    reps = range(args.rep_start, args.rep_start + args.reps)
    order = plan_order(units, specs, reps)
    turns = sum(len(unit["turns"]) for _, unit, _ in order)
    print(f"{len(specs)} cấu hình × {len(units)} unit × {args.reps} vòng = {len(order)} phiên, {turns} lượt chạy.")
    if args.dry_run:
        for problem in problems:
            print(f"  (chạy thật sẽ dừng) {problem}")
        return 0
    if problems:
        print("Chưa chạy được:\n  - " + "\n  - ".join(problems))
        return 2

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = completed_units(read_records(out), units)
    base = OpenAIProvider(api_key=settings.openai_api_key, model=settings.openai_model, embedding_model=settings.embedding_model)
    retriever = ev.Retriever(base, ev.doc_repository(), ev.RetrieverConfig.from_settings(settings))
    audit = cmp.OutcomeCollector()
    audit_logger = ev.logging.getLogger(ev.AUDIT_LOGGER)
    audit_logger.addHandler(audit)
    audit_logger.propagate = False
    meters = {label: TurnMeter(provider) for label, provider in providers.items()}
    runners = {
        label: ev.build_agent_runner(base, retriever, runs[label], agent_provider=meters[label])  # type: ignore[arg-type]
        for label in providers
    }
    manifest = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "configs": [spec.__dict__ for spec in specs], "reps": list(reps), "units": [unit["id"] for unit in units],
        "analysis_model": settings.openai_model, "budget": args.budget, "llm_timeout_s": args.llm_timeout,
        "turn_timeout_s": args.turn_timeout, "max_completion_tokens": args.max_completion,
        "max_steps": settings.agent_max_steps, "max_tool_calls": settings.agent_max_tool_calls,
        "history_turns": settings.agent_history_turns, "identifier_guard": settings.crm_identifier_guard,
    }
    skipped = 0
    try:
        with out.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"_manifest": manifest}, ensure_ascii=False) + "\n")
            for rep, unit, spec in order:
                if (spec.label, rep, unit["id"]) in done:
                    skipped += 1
                    continue
                records = await run_unit(unit, spec, rep, runners[spec.label], meters[spec.label], audit, runs[spec.label])
                for record in records:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
    finally:
        audit_logger.removeHandler(audit)
        await base.close()
        for provider in providers.values():
            close = getattr(provider, "close", None)   # AnthropicProvider chưa có close()
            if close is not None:
                await close()
    print(f"Xong. Bỏ qua {skipped} phiên đã có. Kết quả: {out}")
    return 0


# ---------------------------------------------------------------------------
# Bảng chấm mù và báo cáo (hàm thuần, có test)
# ---------------------------------------------------------------------------

SHEET_COLUMNS = ["blind_id", "turn", "question", "previous_question", "previous_answer", "answer",
                 "reference", "verdict", "note"]


def build_sheet(records: list[dict[str, Any]], seed: int = 20261205) -> tuple[list[dict[str, str]], dict[str, dict[str, Any]]]:
    """Mỗi câu trả lời cần chấm là một dòng với blind_id ngẫu nhiên; thứ tự trong cùng câu hỏi bị xáo.
    Lượt lỗi không có câu trả lời nên không vào bảng. Trả (dòng, khoá blind_id → cấu hình/vòng/lượt)."""
    rng = random.Random(seed)
    previous: dict[tuple[str, int, str], dict[str, Any]] = {}
    for record in sorted(records, key=lambda r: (r["config"], r["rep"], r["unit"], r["index"])):
        previous[(record["config"], record["rep"], record["turn"])] = record
    by_unit: dict[tuple[str, int, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_unit[(record["config"], record["rep"], record["unit"])].append(record)
    rows, key = [], {}
    used: set[str] = set()
    for record in sorted(records, key=lambda r: (r["turn"], r["config"], r["rep"])):
        if not record["graded"] or record["error"]:
            continue
        before = next((r for r in by_unit[(record["config"], record["rep"], record["unit"])] if r["index"] == record["index"] - 1), None)
        blind = f"{rng.getrandbits(32):08x}"
        while blind in used:
            blind = f"{rng.getrandbits(32):08x}"
        used.add(blind)
        key[blind] = {"config": record["config"], "rep": record["rep"], "unit": record["unit"], "turn": record["turn"]}
        rows.append({
            "blind_id": blind, "turn": record["turn"], "question": record["text"],
            "previous_question": before["text"] if before else "", "previous_answer": before["answer"] if before else "",
            "answer": record["answer"], "reference": "", "verdict": "", "note": "",
        })
    rows.sort(key=lambda row: (row["turn"], row["blind_id"]))
    return rows, key


def read_grades(csv_path: Path, key: dict[str, dict[str, Any]]) -> tuple[dict[tuple[str, int, str], str], list[str]]:
    """(cấu hình, vòng, lượt) → verdict; kèm danh sách lỗi (blind_id lạ, verdict sai). Dòng để trống bị bỏ qua."""
    grades: dict[tuple[str, int, str], str] = {}
    problems = []
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            verdict = (row.get("verdict") or "").strip()
            if not verdict:
                continue
            item = key.get(row["blind_id"])
            if item is None:
                problems.append(f"blind_id lạ: {row['blind_id']}")
            elif verdict not in VERDICTS:
                problems.append(f"{row['blind_id']}: verdict {verdict!r} không thuộc {VERDICTS}")
            else:
                grades[(item["config"], item["rep"], item["turn"])] = verdict
    return grades, problems


def _mean(values: list[float]) -> float | None:
    return statistics.mean(values) if values else None


def summarize(records: list[dict[str, Any]], grades: dict[tuple[str, int, str], str] | None = None) -> dict[str, dict[str, Any]]:
    by_config: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_config[record["config"]].append(record)
    out: dict[str, dict[str, Any]] = {}
    for label, rows in sorted(by_config.items()):
        ran = [r for r in rows if r["error"] != "chain_aborted"]
        ok = [r for r in ran if not r["error"]]
        latency = [r["latency_s"] for r in ok]
        agent_costs = [r["cost_agent_usd"] for r in ok]
        priced = all(cost is not None for cost in agent_costs)
        total_cost = sum((r["cost_agent_usd"] or 0.0) + r["cost_other_usd"] for r in ok)
        item: dict[str, Any] = {
            "turns": len(ran), "errors": dict(Counter(r["error"] for r in ran if r["error"])),
            "aborted_after_error": len(rows) - len(ran),
            "final_reasons": dict(Counter(r["final_reason"] for r in ok)),
            "answered": sum(r["final_reason"] == "answered" for r in ok),
            "steps_mean": _mean([r["steps"] for r in ok]),
            "tool_calls_mean": _mean([len(r["tools"]) for r in ok]),
            "crm_query_calls_mean": _mean([r["tools"].count("crm_query") for r in ok]),
            "no_crm_query_turns": sum("crm_query" not in r["tools"] for r in ok),
            "input_tokens_mean": _mean([r["input_tokens"] for r in ok]),
            "cached_tokens_mean": _mean([r["cached_tokens"] for r in ok]),
            "output_tokens_mean": _mean([r["output_tokens"] for r in ok]),
            "reasoning_tokens_mean": _mean([r["reasoning_tokens"] for r in ok if r["reasoning_tokens"] is not None]),
            "latency_p50_s": statistics.median(latency) if latency else None,
            "latency_p95_s": cmp._p95(latency) if latency else None,
            "latency_max_s": max(latency) if latency else None,
            "cost_agent_usd_total": sum(c or 0.0 for c in agent_costs) if priced else None,
            "cost_all_usd_total": total_cost,
            "cost_per_turn_usd": total_cost / len(ok) if ok else None,
            "query_outcomes": dict(Counter(o for r in ok for o in r["query_outcomes"])),
            "tool_errors": dict(Counter(e for r in ok for e in r["tool_errors"])),
            "reject_reasons": dict(Counter(e for r in ok for e in r["reject_reasons"])),
        }
        if grades is not None:
            verdicts = Counter(
                grades[(label, r["rep"], r["turn"])] for r in ok
                if r["graded"] and (label, r["rep"], r["turn"]) in grades
            )
            graded = sum(verdicts.values())
            item["verdicts"] = {name: verdicts.get(name, 0) for name in VERDICTS}
            item["graded"] = graded
            item["correct_rate"] = sum(verdicts[v] for v in CORRECT) / graded if graded else None
            item["lenient_rate"] = sum(verdicts[v] for v in LENIENT) / graded if graded else None
            correct = sum(verdicts[v] for v in CORRECT)
            item["cost_per_correct_usd"] = total_cost / correct if correct else None
        out[label] = item
    return out


def verdict_differences(grades: dict[tuple[str, int, str], str]) -> dict[str, dict[str, str]]:
    """Câu mà các cấu hình có verdict khác nhau (xét vòng nhỏ nhất của mỗi cấu hình)."""
    first: dict[tuple[str, str], tuple[int, str]] = {}
    for (label, rep, turn), verdict in grades.items():
        if (label, turn) not in first or rep < first[(label, turn)][0]:
            first[(label, turn)] = (rep, verdict)
    by_turn: dict[str, dict[str, str]] = defaultdict(dict)
    for (label, turn), (_, verdict) in first.items():
        by_turn[turn][label] = verdict
    return {turn: dict(sorted(v.items())) for turn, v in sorted(by_turn.items()) if len(set(v.values())) > 1}


def print_report(summary: dict[str, dict[str, Any]], differences: dict[str, dict[str, str]] | None) -> None:
    labels = list(summary)

    def cell(value: Any, fmt: str = "") -> str:
        if value is None:
            return "-"
        return format(value, fmt) if fmt else str(value)

    rows = [
        ("lượt chạy", "turns", ""), ("lỗi (lượt)", "errors", ""), ("dừng answered", "answered", ""),
        ("bước LLM tb", "steps_mean", ".1f"), ("gọi tool tb", "tool_calls_mean", ".1f"),
        ("gọi crm_query tb", "crm_query_calls_mean", ".1f"), ("lượt không gọi crm_query", "no_crm_query_turns", ""),
        ("token vào tb", "input_tokens_mean", ".0f"), ("token đọc cache tb", "cached_tokens_mean", ".0f"),
        ("token ra tb", "output_tokens_mean", ".0f"), ("token suy luận tb", "reasoning_tokens_mean", ".0f"),
        ("latency p50 s", "latency_p50_s", ".1f"), ("latency p95 s", "latency_p95_s", ".1f"),
        ("latency max s", "latency_max_s", ".1f"), ("USD agent (tổng)", "cost_agent_usd_total", ".4f"),
        ("USD mọi model (tổng)", "cost_all_usd_total", ".4f"), ("USD / lượt", "cost_per_turn_usd", ".5f"),
    ]
    if any("graded" in item for item in summary.values()):
        rows += [("đã chấm", "graded", ""), ("tỷ lệ đúng", "correct_rate", ".0%"),
                 ("đúng + đúng số có vấn đề", "lenient_rate", ".0%"), ("USD / câu đúng", "cost_per_correct_usd", ".5f")]
    width = max(len(name) for name, _, _ in rows)
    print("\n" + " " * width + "  " + "  ".join(label.rjust(16) for label in labels))
    for name, key, fmt in rows:
        print(name.ljust(width) + "  " + "  ".join(cell(summary[l].get(key), fmt).rjust(16) for l in labels))
    for label in labels:
        item = summary[label]
        print(f"\n[{label}]")
        print(f"  lý do dừng : {item['final_reasons']}")
        print(f"  lỗi lượt   : {item['errors']} (bỏ dở sau lỗi: {item['aborted_after_error']})")
        print(f"  crm_query  : {item['query_outcomes']}")
        print(f"  lỗi tool   : {item['tool_errors']}")
        print(f"  chặn theo lý do: {item['reject_reasons']}")
        if "verdicts" in item:
            print(f"  verdict    : {item['verdicts']}")
    if differences is not None:
        print(f"\nCâu có verdict khác nhau giữa các cấu hình ({len(differences)}):")
        for turn, verdicts in differences.items():
            print(f"  {turn}: {verdicts}")


def sheet_command(args: argparse.Namespace) -> int:
    records = [r for r in read_records(Path(args.input)) if not args.reps or r["rep"] in args.reps]
    rows, key = build_sheet(records, args.seed)
    out_csv, out_key = Path(args.out_csv), Path(args.out_key)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    out_key.write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(rows)} câu trả lời cần chấm: {out_csv}\nKhoá (đừng mở khi chấm): {out_key}")
    return 0


def report_command(args: argparse.Namespace) -> int:
    records = read_records(Path(args.input))
    if not records:
        print("File không có bản ghi.")
        return 2
    grades = differences = None
    if args.grades:
        if not args.key:
            print("--grades cần --key.")
            return 2
        key = json.loads(Path(args.key).read_text(encoding="utf-8"))
        grades, problems = read_grades(Path(args.grades), key)
        for problem in problems:
            print(f"  ! {problem}")
        differences = verdict_differences(grades)
    summary = summarize(records, grades)
    print_report(summary, differences)
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary, "differences": differences}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nĐã ghi {args.json}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="chạy các phiên và ghi JSONL")
    run.add_argument("--config", action="append", required=True, help="nhãn=nhà_cung_cấp:model[:api[:effort]]")
    run.add_argument("--out", required=True)
    run.add_argument("--cases", default=str(CASES))
    run.add_argument("--units", nargs="*", default=[])
    run.add_argument("--reps", type=int, default=1)
    run.add_argument("--rep-start", type=int, default=1)
    run.add_argument("--budget", type=int, default=40000, help="AGENT_TURN_INPUT_BUDGET dùng chung (mặc định production)")
    run.add_argument("--llm-timeout", type=float, default=45.0)
    run.add_argument("--turn-timeout", type=float, default=90.0)
    run.add_argument("--max-completion", type=int, default=4000)
    run.add_argument("--dry-run", action="store_true", help="kiểm cấu hình và dữ liệu, không gọi API")
    sheet = sub.add_parser("sheet", help="sinh bảng chấm mù")
    sheet.add_argument("--in", dest="input", required=True)
    sheet.add_argument("--out-csv", required=True)
    sheet.add_argument("--out-key", required=True)
    sheet.add_argument("--seed", type=int, default=20261205)
    sheet.add_argument("--reps", type=int, nargs="*", default=[], help="chỉ lấy các vòng này (mặc định: mọi vòng)")
    report = sub.add_parser("report", help="tổng hợp số đo (và đúng/sai nếu có bảng chấm)")
    report.add_argument("--in", dest="input", required=True)
    report.add_argument("--grades")
    report.add_argument("--key")
    report.add_argument("--json")
    args = parser.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    if args.command == "run":
        return asyncio.run(run_command(args))
    return sheet_command(args) if args.command == "sheet" else report_command(args)


if __name__ == "__main__":
    sys.exit(main())
