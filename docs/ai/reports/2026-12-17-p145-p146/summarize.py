"""Kiểm và tổng hợp CSV P1.4.5–6 ngoại tuyến. Chạy với Python 3.10+."""
import csv
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path


def read(name):
    with Path(__file__).with_name(name + ".csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def distribution(data):
    z = sorted(map(float, data))
    return "/".join(f"{v:.2f}" for v in (st.mean(z), st.median(z), z[math.ceil(.9 * len(z)) - 1]))


def retrieval():
    groups = defaultdict(list)
    for row in read("retrieval"):
        groups[row["phase"], row["arm"]].append(row)
    for key, rows in sorted(groups.items()):
        fields = ("candidate_ref", "rank_ref", "ref_in_prompt") if key[0] == "docs" else ("matched", "shown", "dest")
        samples = [row for row in rows if row["rnd"] == "0"]
        assert len(samples) * 5 == len(rows)
        for r in samples:
            repeats = [x for x in rows if x["id"] == r["id"]]
            assert {x["rnd"] for x in repeats} == set("01234")
            assert all(x[k] == r[k] for k in fields for x in repeats)
        print(*key, len(samples), {k: sum(int(r[k]) > 0 for r in samples) for k in fields},
              "ms", distribution(r["exec_ms"] for r in rows))
    for arm in ("off", "on"):
        cases = [r for r in read("guards") if r["flag"] == arm]
        assert len(cases) == 126
        assert all(r["intend"] == r["read"] == r["target"] for r in cases)
        for label, fields in (("repeat", {"repeat", "exact", "same_axis", "new_exact"}),
                              ("variant", {"paraphrase", "near"}),
                              ("contrast", {"negative", "different", "contrast"})):
            sub = [r for r in cases if r["group"] in fields]
            print(arm, label, sum(int(r["read"]) for r in sub), "/", len(sub))


def answers():
    rows = read("answers")
    paired = defaultdict(dict)
    for r in rows:
        key = r["phase"], r["id"], r["repeat"], r["run"]
        paired[key][r["arm"]] = r
    pairs = [g for g in paired.values() if "A" in g]
    assert len(rows) == 112 and len(pairs) == 52
    for g in pairs:
        a, b = g["A"], g["B"]
        reverse = paired[a["phase"], a["id"], a["repeat"], str(1 - int(a["run"]))]
        assert int(a["sequence"]) - int(b["sequence"]) == int(reverse["B"]["sequence"]) - int(reverse["A"]["sequence"])
        assert all(g[k]["prompt_hash"] == reverse[k]["prompt_hash"] for k in "AB")
    for label, sub in (("all", pairs), ("run0", [g for g in pairs if g["A"]["run"] == "0"]),
                       ("run1", [g for g in pairs if g["A"]["run"] == "1"]),
                       ("changed", [g for g in pairs if g["A"]["prompt_hash"] != g["B"]["prompt_hash"]]),
                       ("same", [g for g in pairs if g["A"]["prompt_hash"] == g["B"]["prompt_hash"]])):
        for arm in "AB":
            print(label, arm, len(sub), *(distribution(g[arm][k] for g in sub)
                  for k in ("est_first_ms", "est_total_ms", "output_tokens")))
    for phase, case, terms in [
        ("docs", "K02", ["diagnostic"]), ("docs", "K02", ["diagnostic", "nc bit"]),
        ("review", "K02", ["diagnostic", "nc bit"]), ("docs", "K06", ["12010", "12017"]),
        ("reapproved", "K03", ["offset", "ảnh"]),
    ]:
        sub = [g for g in pairs if g["A"]["phase"] == phase and g["A"]["id"] == case]
        print(phase, case, terms, len(sub), {arm: sum(all(term in g[arm]["answer"].casefold() for term in terms)
                                                     for g in sub) for arm in "AB"})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    retrieval()
    answers()
