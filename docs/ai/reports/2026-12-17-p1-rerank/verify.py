"""Kiểm tra các cặp và tính lại số liệu P1 từ CSV. Không kết nối DB hoặc API."""
import csv
import math
import statistics
from collections import Counter
from pathlib import Path


def read(name):
    with Path(__file__).with_name(name + ".csv").open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def paired(name, keys, n):
    rows = read(name)
    counts = Counter(tuple(row[k] for k in keys) + (row["condition"],) for row in rows)
    assert len(rows) == 2 * n and len(counts) == len(rows)
    assert all(counts[key[:-1] + (ab,)] == 1 for key in counts for ab in "AB")
    return rows


def timing(rows, field):
    values = sorted(float(row[field]) for row in rows)
    return round(statistics.median(values), 3), values[math.ceil(.90 * len(rows)) - 1]


def main():
    retrieval = paired("retrieval", ["suite", "id", "rep"], 330)
    reviews = paired("verified", ["pair", "case", "variant", "group"], 630)
    answers = paired("answers", ["id"], 40)
    integrated = paired("integrated", ["id"], 12)
    repeat = paired("recheck", ["id", "rep"], 10)
    hashes = {(x["id"], x["condition"]): x["source_hash"] for x in answers}
    assert all(hashes[x["id"], x["condition"]] == x["source_hash"] for x in repeat)
    assert all(row["read"] == row["intend"] == row["target"] for row in reviews)
    assert len(read("analysis")) == 28
    grades = read("grades")
    assert {x["id"] for x in grades} == {x["id"] for x in answers}
    assert all(int(x["score_b"]) - int(x["score_a"]) == int(x["delta"]) for x in grades)
    print("p50 / p90 (ms)")
    for ab in "AB":
        for suite in ("fixed", "flow"):
            cases = [r for r in retrieval if r["condition"] == ab and r["suite"] == suite]
            counts = Counter((r["id"], r["rank_ref"]) for r in cases)
            assert set(counts.values()) == {5}
            print(suite, ab, "top3", sum(0 < int(rank) <= 3 for _, rank in counts),
                  "context", sum(int(rank) > 0 for _, rank in counts), "n", len(counts),
                  "exec", timing(cases, "exec_ms"), "rerank", timing(cases, "rerank_ms"))
        for group in sorted({r["group"] for r in reviews}):
            cases = [r for r in reviews if r["condition"] == ab and r["group"] == group]
            counts = Counter((r["case"], r["variant"], r["read"]) for r in cases)
            assert set(counts.values()) == {5}
            print(group, ab, sum(int(x[-1]) for x in counts), "/", len(counts), timing(cases, "execution_ms"))
        for name, rows in [("generation", answers), ("integrated", integrated)]:
            sub = [x for x in rows if x["condition"] == ab]
            print(name, ab, "first", timing(sub, "first_ms"), "done", timing(sub, "done_ms"))
        print("scores", ab, Counter(int(x["score_" + ab.lower()]) for x in grades))
    print("embedding inputs, tokens", *(sum(int(x[k]) for x in read("usage")) for k in ("n", "tokens")))


if __name__ == "__main__":
    main()
