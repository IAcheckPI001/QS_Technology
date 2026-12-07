"""Hàm thuần và luồng thu thập của `evals/crm_ground_truth.py`, chạy với CRM giả. Không cần token hay mạng."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import httpx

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


gt = _load("crm_ground_truth")
mc = _load("run_crm_model_compare")


def test_periods():
    p = gt.Periods(date(2026, 12, 5))
    assert (p.month_start, p.prev_month_start, p.prev_month_end) == (date(2026, 12, 1), date(2026, 11, 1), date(2026, 11, 30))
    assert p.quarter_start == date(2026, 10, 1)
    assert p.cutoff_30d == date(2026, 11, 5)
    assert p.month_of(2026, 11) == (date(2026, 11, 1), date(2026, 11, 30))
    assert p.month_of(2026, 12) == (date(2026, 12, 1), date(2026, 12, 31))
    assert gt.Periods(date(2027, 1, 3)).prev_month_start == date(2026, 12, 1)


def test_builders():
    assert gt.flt("a", "is_null") == {"field": "a", "op": "is_null"}
    assert gt.flt("a", "in", [1, 2]) == {"field": "a", "op": "in", "value": ["1", "2"]}
    assert gt.flt("a", "eq", True) == {"field": "a", "op": "eq", "value": "True"}
    body = gt.agg("customers", dims=["x"], filters=[gt.NOT_SPAM], totals=True)
    assert body["metrics"] == ["count"] and body["dimensions"] == ["x"] and body["totals"] is True
    assert "totals" not in gt.agg("customers")
    assert "metrics" not in gt.lst("customers", ["code"])


def test_first_number_and_column():
    assert gt.first_number({"rows": [{"count": 7}]}) == 7
    assert gt.first_number({"rows": [{"count_distinct_ref_id": "40"}]}) == 40
    assert gt.first_number({"error": "x"}) is None
    assert gt.column({"rows": [{"a__b": 1}, {"a__b": None}, {"a__b": 3}]}, "a.b") == [1, 3]


def test_groups_cover_every_graded_turn():
    turns = {t["id"] for u in mc.load_units() for t in u["turns"] if t["graded"]}
    covered = {t for group in gt.GROUPS.values() for t in group}
    assert turns <= covered, sorted(turns - covered)
    assert covered <= turns, sorted(covered - turns)


def test_collect_with_fake_crm():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path.endswith("/datasets"):
            return httpx.Response(200, json=[{"name": "customers", "description": "khách"}])
        if "/tables/" in request.url.path:
            return httpx.Response(200, json={"columns": [{"name": "id", "type": "uuid"}]})
        body = json.loads(request.content)
        if body["dataset"] == "user_profiles" and "filters" in body and body["filters"][0]["field"] == "first_name":
            return httpx.Response(200, json={"rows": [
                {"user_id": "u-1", "first_name": "Hiếu", "user_id__is_active": True}], "totals": None})
        if body["dataset"] == "product_items":
            return httpx.Response(400, json={"error": "unknown dimension"})
        return httpx.Response(200, json={"rows": [{"id": "c-1", "count": 3, "user_id": "u-1"}], "totals": {"count": 3}})

    client = gt.CrmReportClient("https://crm.test", timeout_s=5, transport=httpx.MockTransport(handler))
    ctx = gt.Ctx(client, "tok", gt.Periods(date(2026, 12, 5)))
    asyncio.run(gt.collect(ctx))
    output = gt.build_output(ctx, date(2026, 12, 5))
    assert set(output["groups"]) == set(gt.GROUPS)
    assert all(group["queries"] for group in output["groups"].values())
    assert gt.error_count(output) >= 1                       # truy vấn 400 được ghi, không làm dừng đợt
    assert "tok" not in json.dumps(output)                    # token không rơi vào kết quả
    assert any("customers" in q["body"]["dataset"] for g in output["groups"].values() for q in g["queries"] if "body" in q)
