"""Offline analysis of the P1.4.7 paired lab measurements (Python 3.10+)."""
import csv
import math
import statistics
from pathlib import Path


def load(name):
    with Path(__file__).with_name(name + ".csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def summary(rows, key):
    values = sorted(float(r[key]) for r in rows)
    return "/".join(f"{x:.2f}" for x in (
        statistics.mean(values), statistics.median(values), values[math.ceil(len(values) * .90) - 1]))


def measure():
    retrieval = load("retrieval")
    assert len(retrieval) == 1500
    quiet = load("quiet")
    assert len(quiet) == len(retrieval)
    for x, y in zip(retrieval, quiet):
        assert all(x[k] == y[k] for k in x if k not in {"exec_ms", "build_ms"})
    for arm in "AB":
        variants = [r for r in quiet if r["arm"] == arm and r["group"] in {"variant", "fresh"}]
        print(arm, "isolated", len(variants), summary(variants, "exec_ms"))
        for group in ("same", "variant", "fresh", "contrast", "fresh_neg", "all_variants"):
            sub = [r for r in retrieval if r["arm"] == arm and (
                r["group"] == group or (group == "all_variants" and r["group"] in {"variant", "fresh"}))]
            first = [r for r in sub if r["rnd"] == "0"]
            metrics = ("read", "edit", "wrong_read", "wrong_edit", "in_prompt")
            for r in first:
                repeats = [x for x in sub if x["id"] == r["id"]]
                assert {x["rnd"] for x in repeats} == set("01234")
                assert all(x[k] == r[k] for x in repeats for k in metrics)
            print(arm, group, len(first), *(sum(int(r[k]) for r in first) for k in metrics),
                  summary(sub, "exec_ms"))
        for filename in ("collision", "rewrite"):
            for expected in ("1", "0"):
                sub = [r for r in load(filename) if r["arm"] == arm and r["expected"] == expected]
                if sub:
                    print(arm, filename, expected, len(sub), *(sum(int(r[k]) for r in sub) for k in metrics[:-1]))

    answers = load("answers")
    index = {(r["id"], r["run"], r["arm"]): r for r in answers}
    assert len(answers) == len(index) == 88
    for (case, run, arm), row in index.items():
        flip = str(1 - int(run))
        assert row["prompt_hash"] == index[case, flip, arm]["prompt_hash"]
        assert (int(index[case, run, "A"]["seq"]) - int(index[case, run, "B"]["seq"])
                == int(index[case, flip, "B"]["seq"]) - int(index[case, flip, "A"]["seq"]))
    for arm in "AB":
        subset = [r for r in answers if r["arm"] == arm]
        for kind, rows in [
            ("all", subset),
            ("paraphrases", [r for r in subset if r["group"] in ("fresh", "variant")]),
            ("identical", [r for r in subset if r["prompt_hash"] == index[r["id"], r["run"],
                          "A" if arm == "B" else "B"]["prompt_hash"]]),
        ]:
            print(arm, kind, len(rows), *(summary(rows, k) for k in
                  ("est_first_ms", "est_total_ms", "gen_ms", "output_tokens")))
        for prefix, markers in [
            ("M02", ("copy", "rút usb")), ("M03", ("simulator", "không nhấn")),
            ("K03", ("offset",)), ("K07", ("biến tần", "sơ đồ")),
            ("N02", ("phiên bản",)), ("N01", ("220", "140", "30")),
        ]:
            sub = [r for r in subset if r["id"].startswith(prefix) and r["group"] in {"variant", "fresh"}]
            print(arm, prefix, sum(all(m in r["answer"].casefold() for m in markers) for r in sub), len(sub))


if __name__ == "__main__":
    measure()
