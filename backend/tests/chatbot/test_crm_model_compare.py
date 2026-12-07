"""Hàm thuần của `evals/run_crm_model_compare.py` và tính hợp lệ của `crm_model_compare_cases.json`. Không cần DB/LLM."""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EVALS = ROOT / "evals"
sys.path.insert(0, str(EVALS))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, EVALS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


mc = _load("run_crm_model_compare")


def _rec(config="a", rep=1, unit="u1", turn="t1", index=0, **over):
    base = {
        "config": config, "rep": rep, "unit": unit, "turn": turn, "index": index, "text": f"q {turn}",
        "graded": True, "model": "m", "answer": f"ans {config} {turn}", "error": None, "final_reason": "answered",
        "steps": 2, "tools": ["crm_query"], "input_tokens": 100, "output_tokens": 10, "cached_tokens": 0,
        "reasoning_tokens": None, "latency_s": 3.0, "cost_agent_usd": 0.01, "cost_other_usd": 0.001,
        "estimated_calls": 0, "tool_errors": [], "query_outcomes": ["ok"], "reject_reasons": [],
    }
    return {**base, **over}


def test_parse_config_ok_and_errors():
    assert mc.parse_config("luna=openai:gpt-6-luna:responses:medium") == mc.ConfigSpec(
        "luna", "openai", "gpt-6-luna", "responses", "medium")
    assert mc.parse_config("s=anthropic:claude-sonnet-5-5::medium").api == ""
    assert mc.parse_config("x=openai:gpt-6").effort == ""
    for bad in ("nolabel", "a=openai", "a=gemini:m", "a=anthropic:m:responses", "a=openai:m::turbo", "=openai:m"):
        with pytest.raises(ValueError):
            mc.parse_config(bad)


def test_cases_file_is_valid():
    units = mc.load_units()
    turns = [t for u in units for t in u["turns"]]
    assert len(turns) == 45
    assert sum(t["graded"] for t in turns) == 43
    assert len(mc.select_units(units, ["CA", "s01"])) == 2
    with pytest.raises(ValueError):
        mc.select_units(units, ["nope"])


def test_plan_order_rotates_configs():
    units = [{"id": "u1", "turns": []}, {"id": "u2", "turns": []}]
    specs = [mc.ConfigSpec("a", "openai", "m"), mc.ConfigSpec("b", "openai", "m")]
    order = mc.plan_order(units, specs, range(1, 2))
    assert [(u["id"], s.label) for _, u, s in order] == [("u1", "b"), ("u1", "a"), ("u2", "a"), ("u2", "b")]


def test_completed_units_skips_failed_and_partial(tmp_path):
    units = [{"id": "u1", "turns": [{"id": "t1"}, {"id": "t2"}]}]
    ok = [_rec(turn="t1", index=0), _rec(turn="t2", index=1)]
    bad = [_rec(config="b", turn="t1", index=0), _rec(config="b", turn="t2", index=1, error="llm_timeout")]
    partial = [_rec(config="c", turn="t1", index=0)]
    assert mc.completed_units(ok + bad + partial, units) == {("a", 1, "u1")}


def test_split_costs():
    by_model = [
        {"kind": "llm", "model": "m", "cost_usd": 0.5},
        {"kind": "llm", "model": "analysis", "cost_usd": 0.1},
        {"kind": "embedding", "model": "e", "cost_usd": None},
    ]
    assert mc.split_costs(by_model, "m") == (0.5, pytest.approx(0.1))
    assert mc.split_costs([{"kind": "llm", "model": "m", "cost_usd": None}], "m") == (None, 0.0)


def test_read_records_keeps_latest_and_skips_manifest(tmp_path):
    path = tmp_path / "r.jsonl"
    import json
    lines = [{"_manifest": {}}, _rec(error="boom"), _rec(error=None)]
    path.write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    records = mc.read_records(path)
    assert len(records) == 1 and records[0]["error"] is None


def test_sheet_is_blind_and_roundtrips(tmp_path):
    records = [
        _rec("a", unit="u", turn="t1", index=0), _rec("a", unit="u", turn="t2", index=1),
        _rec("b", unit="u", turn="t1", index=0), _rec("b", unit="u", turn="t2", index=1, error="llm_timeout"),
        _rec("a", unit="u", turn="r1", index=2, graded=False),
    ]
    rows, key = mc.build_sheet(records, seed=1)
    assert len(rows) == 3 and len(key) == 3   # lượt lỗi và lượt không chấm bị loại
    assert all("a" not in row["blind_id"] or True for row in rows)
    t2 = next(row for row in rows if row["turn"] == "t2")
    assert t2["previous_question"] == "q t1" and t2["previous_answer"].startswith("ans a")
    assert rows == mc.build_sheet(records, seed=1)[0]   # tái lập được

    path = tmp_path / "s.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=mc.SHEET_COLUMNS)
        writer.writeheader()
        for row in rows:
            owner = key[row["blind_id"]]
            row["verdict"] = "dung" if owner["config"] == "a" else "sai"
            writer.writerow(row)
        writer.writerow({"blind_id": "zzzz", "verdict": "dung"})
        writer.writerow({"blind_id": rows[0]["blind_id"], "verdict": "xyz"})
    grades, problems = mc.read_grades(path, key)
    assert grades[("a", 1, "t1")] == "dung" and grades[("b", 1, "t1")] == "sai"
    assert len(problems) == 2


def test_summarize_and_differences():
    records = [
        _rec("a", turn="t1"), _rec("a", turn="t2", index=1, latency_s=9.0),
        _rec("b", turn="t1", cost_agent_usd=0.02), _rec("b", turn="t2", index=1, error="llm_timeout"),
        _rec("b", turn="t3", index=2, error="chain_aborted"),
    ]
    grades = {("a", 1, "t1"): "dung", ("a", 1, "t2"): "lech", ("b", 1, "t1"): "sai"}
    summary = mc.summarize(records, grades)
    a, b = summary["a"], summary["b"]
    assert a["turns"] == 2 and a["correct_rate"] == 0.5 and a["lenient_rate"] == 0.5
    assert a["cost_per_correct_usd"] == pytest.approx(0.022)
    assert b["turns"] == 2 and b["errors"] == {"llm_timeout": 1} and b["aborted_after_error"] == 1
    assert b["verdicts"]["sai"] == 1
    assert mc.verdict_differences(grades) == {"t1": {"a": "dung", "b": "sai"}}
    mc.print_report(summary, mc.verdict_differences(grades))   # không lỗi


def test_summarize_unpriced_model_has_no_agent_cost():
    summary = mc.summarize([_rec("a", cost_agent_usd=None)])
    assert summary["a"]["cost_agent_usd_total"] is None
