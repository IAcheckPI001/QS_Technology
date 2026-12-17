"""Rebuild paired lab metrics from retained CSVs. No credentials, databases or API calls."""
import csv
import math
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).parent


def read(filename):
    with (ROOT / (filename + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def stats(values):
    v = sorted(values)
    return tuple(round(t, 2) for t in (mean(v), median(v), v[math.ceil(.9 * len(v)) - 1]))


def total(rows, *cols):
    return [sum(int(r[c]) for r in rows) for c in cols]


ret = read("retrieval")
assert len(ret) == 620 and len({r["id"] for r in ret}) == 62
assert sum(int(r["flag"]) for r in read("audit")) == 1
for name, n in [("retrieval", 62), ("short_review", 62), ("two_reviews", 62),
                ("stress", 24), ("regression", 150), ("collision", 45)]:
    raw = read(name)
    for arm in "AB":
        rr = [r for r in raw if r["arm"] == arm and r["rnd"] == "0"]
        assert len(rr) == n
        assert all(r["read"] == r["edit"] == r.get("shown", r.get("in_prompt")) for r in rr)
        print(name, arm, n, "targets / read / wrong read / wrong edit",
              total(rr, "expected", "read", "wrong_read", "wrong_edit"))

for arm in "AB":
    hist = [r for r in read("history") if r["arm"] == arm]
    assert len(hist) == 36
    print("history", arm, total(hist, "first_ok", "model_ok", "lang_ok"))

cases = {}
for key in sorted({r["id"] for r in ret}):
    for arm in "AB":
        rr = [r for r in ret if r["id"] == key and r["arm"] == arm]
        assert sorted(r["rnd"] for r in rr) == list("01234")
        for field in ("read", "edit", "wrong_read", "wrong_edit", "shown", "fast",
                      "analysis_model_ms", "rewrite", "domain", "intent", "models"):
            assert len({r[field] for r in rr}) == 1
        assert rr[0]["language"] == "vi" and rr[0]["subs"] == "1"
        model = float(rr[0]["analysis_model_ms"])
        assert (model == 0) == (rr[0]["fast"] == "1")
        local = median(float(r["local_ms"]) for r in rr)
        pre = median(sum(float(r[c]) for c in ("local_ms", "exec_ms", "build_ms")) for r in rr)
        cases[key, arm] = dict(rr[0], analysis=model + local, pre=model + pre)
    assert cases[key, "A"]["origin"] == cases[key, "B"]["origin"]
    assert cases[key, "A"]["models"] == cases[key, "B"]["models"]

complex_ids = sorted(k for (k, a), r in cases.items() if a == "A" and r["panel"] == "1" and r["group"] != "positive")
assert len(complex_ids) == 30
fast = [k for k in complex_ids if cases[k, "B"]["fast"] == "1"]
slow = [k for k in complex_ids if k not in fast]
history = [k for k in complex_ids if "_" not in k]
conditions = [k for k in complex_ids if "_" in k]
assert len(history) == 14 and len(conditions) == 16
expected = {
    "K01": "guide.installation", "K02": "guide.operation guide.configuration",
    "K03": "guide.operation guide.configuration", "K04": "guide.configuration",
    "K06": "guide.configuration", "K07": "guide.installation guide.configuration",
    "K08": "guide.configuration", "M02": "guide.operation", "M03": "guide.operation",
    "M07": "guide.operation troubleshoot.error", "S02": "troubleshoot.error",
    "S03": "troubleshoot.error", "S04": "troubleshoot.error", "S08": "troubleshoot.error",
    "K07_21": "guide.installation", "K07_31": "guide.installation", "N05_31": "guide.installation",
    "M02_21": "guide.operation", "M02_31": "guide.operation", "M03_21": "guide.operation",
}
assert set(history).issubset(expected)
for arm in "AB":
    correct = [k for k in complex_ids if cases[k, arm]["intent"] in expected.get(k, "lookup.product_info").split()
               and cases[k, arm]["domain"] == ("technical_docs" if k in expected else "product_catalog")]
    print("intent and scope", arm, len(correct), "missed", sorted(set(complex_ids) - set(correct)))
    print("complex", arm, "targets, read, fast", total([cases[k, arm] for k in complex_ids], "expected", "read", "fast"))
    print("retrieval", stats(float(r["exec_ms"]) for r in ret if r["id"] in complex_ids and r["arm"] == arm))
    print("8s+", [k for k in complex_ids if float(cases[k, arm]["analysis_model_ms"]) > 8000])

answers = read("answers")
scores = read("scores")
assert len(answers) == len(scores) == 92
scored = {(r["id"], r["arm"], r["n"]): r for r in scores}
assert len(scored) == 92
data = {}
for r in answers:
    key, arm, n = r["id"], r["flag"], r["n"]
    index = key, arm, n
    assert index not in data and cases[key, arm]["panel"] == "1"
    verdict = scored[index]
    assert verdict["grade"] in ("pass", "partial", "fail")
    before = cases[key, arm]["pre"]
    data[index] = dict(verdict, first_ms=before + int(r["first"]), full_ms=before + int(r["ms"]),
                       gen_ms=int(r["ms"]), tokens=int(r["output"]), analysis_ms=cases[key, arm]["analysis"])
repeats = sorted(k for (k, a, n) in data if n == "1" and a == "A")
assert len(repeats) == 8 and set(repeats) <= set(complex_ids)
for name, group in [("complex", complex_ids), ("new_fast", fast), ("fallback", slow),
                    ("conditions", conditions), ("history14", history), ("repeat", repeats)]:
    n = "1" if name == "repeat" else "0"
    for arm in "AB":
        rows = [data[k, arm, n] for k in group]
        print(name, arm, len(rows), "pass / partial / fail", [sum(r["grade"] == g for r in rows)
              for g in ("pass", "partial", "fail")], "analysis / first / full / gen / tokens",
              *(stats(r[c] for r in rows) for c in ("analysis_ms", "first_ms", "full_ms", "gen_ms", "tokens")))
    print("B faster first/full", [sum(data[k, "B", n][m] < data[k, "A", n][m] for k in group)
                                  for m in ("first_ms", "full_ms")])
    print("paired savings full ms", stats(data[k, "A", n]["full_ms"] - data[k, "B", n]["full_ms"] for k in group))
for arm in "AB":
    print("direct", arm, sum(data[k, arm, "0"]["direct"] == "1" for k in conditions))
    print("repeat consistency", arm, sum(data[k, arm, "0"]["position"] == data[k, arm, "1"]["position"] for k in repeats))
    pairs = [(k + "_2" + n, k + "_3" + n) for n in ("0", "1") for k in ("M02", "M03", "K07", "K03")
             if (k, n) != ("K03", "1")]
    changed = [(u, v) for u, v in pairs if data[u, arm, "0"]["position"] != data[v, arm, "0"]["position"]]
    print("paraphrases", arm, len(pairs) - len(changed), "of", len(pairs), "different", changed)

if __name__ == "__main__":
    with (ROOT / "pairs.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "question", "fast_B", "intent_A", "intent_B", "review_A", "review_B",
                         "grade_A", "grade_B", "first_A_ms", "first_B_ms", "full_A_ms", "full_B_ms", "saved_ms"])
        for k in complex_ids:
            a, b = cases[k, "A"], cases[k, "B"]
            x, y = data[k, "A", "0"], data[k, "B", "0"]
            writer.writerow([k, a["origin"], b["fast"], a["intent"], b["intent"], a["read"], b["read"],
                             x["grade"], y["grade"], round(x["first_ms"]), round(y["first_ms"]),
                             round(x["full_ms"]), round(y["full_ms"]), round(x["full_ms"] - y["full_ms"])])
