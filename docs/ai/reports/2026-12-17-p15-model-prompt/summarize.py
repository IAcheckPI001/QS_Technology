"""Recalculate paired retrieval, answer and repeated analysis results, offline."""
import asyncio
from statistics import mean, median
from replay import load, save, questions, replay

analysis = {(r["id"], r["arm"]): r for r in load("analysis")}
retrieval = load("retrieval")
assert len(retrieval) == 372
sources = {}
for r in retrieval:
    key = r["id"], r["arm"]
    sources.setdefault(key, []).append(r)
for key, rows in sources.items():
    assert len(rows) == 3 and {r["rnd"] for r in rows} == {"0", "1", "2"}
    assert all(r["read"] == r["edit"] == r["shown"] for r in rows)
    assert len({(r["read"], r["wrong_read"], r["wrong_edit"]) for r in rows}) == 1
    assert all(r["rewrite"] == analysis[key]["rewrite"] for r in rows)

for arm in ("A", "B3", "C"):
    rows = [sources[k, analysis[k, arm]["origin"]][0] for k, a in sources if a == "A"]
    print(arm, "expected/read/wrong/wrong-edit", *(sum(int(r[c]) for r in rows)
          for c in ("expected", "read", "wrong_read", "wrong_edit")))
    print("miss", [r["id"] for r in rows if r["read"] != r["expected"]])

answers = load("answers") + load("generation")
assert len(answers) == 120
paired = {}
for x in answers:
    k, arm = x["id"], x["arm"]
    row = analysis[k, "C" if arm == "C2" else arm]
    base = row["origin"]
    runs = sources[k, base]
    assert runs[0]["panel"] == "1"
    before = int(row["ms"]) + median(sum(float(r[c]) for c in ("local_ms", "exec_ms", "build_ms")) for r in runs)
    paired[k, arm] = dict(x, first_est=before + int(x["first"]), full_est=before + int(x["ms"]))
ids = sorted({k for k, _ in paired})
assert len(ids) == 30 and len(paired) == 120
for k in ids:
    assert paired[k, "C"]["sources"] == paired[k, "C2"]["sources"] == paired[k, analysis[k, "C"]["origin"]]["sources"]


def stats(values):
    a = sorted(float(x) for x in values)
    return [round(mean(a), 1), round(median(a), 1), round(a[26], 1)]


for arm in ("A", "B3", "C", "C2"):
    print(arm, "gen, first, full, output", *(stats(paired[k, arm][m] for k in ids)
          for m in ("ms", "first_est", "full_est", "output")))
scores = load("scores")
assert len(scores) == 120 and {(x["id"], x["arm"]) for x in scores} == set(paired)
for arm in ("A", "B3", "C", "C2"):
    print(arm, "pass/partial/fail", [sum(r["arm"] == arm and r["grade"] == g for r in scores)
                                    for g in ("pass", "partial", "fail")])
for a, b in (("A", "B3"), ("A", "C"), ("A", "C2"), ("C", "C2")):
    print(a, b, "faster first/full", *(sum(paired[k, b][m] < paired[k, a][m] for k in ids)
          for m in ("first_est", "full_est")))
save("pairs", [dict(id=k, question=questions[k]["question"], hybrid=analysis[k, "C"]["origin"],
                    **{arm + "_" + m: round(paired[k, arm][m]) for arm in ("A", "B3", "C", "C2")
                       for m in ("first_est", "full_est")}) for k in ids])


async def repeats():
    rows = []
    for raw in load("repeat"):
        k, arm = raw["id"], raw["arm"]
        s, _, _ = await replay(questions[k], arm, raw)
        sub = s.analysis.sub_queries[0]
        old = analysis[k, arm]
        rows.append(dict(id=k, arm=arm, first_intent=old["intent"], next_intent=sub.intent,
                         first_lang=old["language"], next_lang=s.analysis.language,
                         first_ms=old["ms"], next_ms=raw["ms"]))
    assert len(rows) == 16
    save("stability", rows)
    for arm in ("A", "B3"):
        print(arm, "changed", [r["id"] for r in rows if r["arm"] == arm and
              (r["first_intent"], r["first_lang"]) != (r["next_intent"], r["next_lang"])])


asyncio.run(repeats())
