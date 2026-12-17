"""Verify and summarize recorded CRM DEV trials without calling services."""
from collections import Counter
import csv
from pathlib import Path
from statistics import mean, median

def load(name):
    with Path(__file__).with_name(name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

rows = load("turns.csv")
assert len(rows) == 60
cost = sum(float(r["usd"]) for r in rows)
assert cost < .06
print("Chat trace USD", round(cost, 8))
baseline = {}
for arm in ("A", "B", "C2"):
    trial = [r for r in rows if r["arm"] == arm]
    assert [int(r["case"]) for r in trial] == list(range(1, 21))
    if not baseline:
        baseline = trial
    assert [r["question"] for r in trial] == [r["question"] for r in baseline]
    print(arm, Counter(r["grade"] for r in trial), Counter(r["mode"] for r in trial))
    print("verified", [r["case"] for r in trial if r["verified"]])
    print("faster", sum(int(b["done_ms"]) < int(a["done_ms"]) for a, b in zip(baseline, trial)))
    for key in ("first_ms", "done_ms", "analysis_ms", "execution_ms"):
        values = [float(r[key]) for r in trial]
        print(key, "mean, p50, p90, complex mean, mean without first", *(
            round(x, 2) for x in (mean(values), median(values), sorted(values)[17],
                                  mean(values[12:]), mean(values[1:]))))
reviews = load("review.csv")
assert len(reviews) == 124
for arm in ("A", "B"):
    sample = [r for r in reviews if r["arm"] == arm]
    assert len({r["id"] for r in sample}) == 62
    assert all(r["read"] == r["edit"] == r["shown"] for r in sample)
    print(arm, {k: sum(int(r[k]) for r in sample)
                for k in ("expected", "read", "shown", "edit", "wrong_read", "wrong_edit")})
