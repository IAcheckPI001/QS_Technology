"""Offline audit for P1.4.8. Uses only the anonymized CSV files in this directory."""
import csv
import math
import re
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).parent
MODELS = dict(zip("N01 N02 N03 N04 N05 N06 N07 N08 M02 M03 K03 K07".split(),
                  "F54 F86 F10T F54 F86 F10T F86 F54 F86 F10T F10T F86".split()))
# Markers for the material qualifier in each question, independent of app patterns.
# Order is 20 (equivalent), 21 (contrast), 30 (equivalent), 31 (contrast).
MARKERS = {
    "N01": ["kích thước tổng thể", "lỗ khoét", "kích thước.*bộ điều khiển", "màn hình.*inch"],
    "N02": ["cảm ứng", "cảm ứng đa điểm", "cảm ứng", "cảm ứng.*găng tay"],
    "N03": ["bù dao", "bù dao.*trục z", "bù dao", "bù chiều dài dao.*z"],
    "N04": ["rtcp", "rtcp.*5 trục", "rtcp", r"\btcp\b.*không hỏi rtcp"],
    "N05": ["điện áp nguồn", "điện áp.*ngõ ra", "điện áp nguồn cấp", "(?=.*24 v)(?=.*cảm biến)(?=.*chân)"],
    "N06": ["tuổi thọ dao", "tuổi thọ dao.*theo thời gian", "tuổi thọ dao", "tuổi thọ dao.*số lần gia công"],
    "N07": ["truyền thông", "truyền thông.*modbus", "truyền thông", "truyền thông.*rs485"],
    "N08": ["xem trước chương trình", "xem trước chương trình.*3d", "xem trước chương trình", "xem trước.*usb"],
    "M02": [r"từ usb vào bộ nhớ.*f86", r"từ .*f86 sang usb", r"từ usb vào bộ nhớ.*f86", r"từ .*f86 ra usb"],
    "M03": ["mô phỏng.*không chạy máy thật", "vừa chạy máy thật vừa xem mô phỏng",
            "mô phỏng.*không chạy máy thật", "(?=.*đang chạy gia công)(?=.*mô phỏng đồng thời)"],
    "K03": [f"bù mòn dao.*trục {axis}.*(đường kính hay bán kính|bán kính hay đường kính)" for axis in "xzxy"],
    "K07": ["nhận.*đạt tốc độ.*biến tần.*không phải.*ra đặt tốc độ", "đặt tốc độ.*không phải.*vào báo đạt",
            "phản hồi đạt tốc độ.*không.*điều tốc", "điều tốc.*không.*phản hồi đạt tốc độ"],
}


def load(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def stats(values):
    a = sorted(values)
    return tuple(round(x, 2) for x in (mean(a), median(a), a[math.ceil(.9 * len(a)) - 1]))


def label(key):
    group, suffix = key.split("_")
    if group == "K03":
        allowed = ("guide.operation", "guide.configuration")
    elif group == "K07" or key == "N05_31":
        allowed = ("guide.installation",)
    elif group.startswith("M") and key != "M03_31":
        allowed = ("guide.operation",)
    else:
        allowed = ("lookup.product_info",)
    domain = "technical_docs" if allowed[0].startswith("guide") else "product_catalog"
    marker = MARKERS[group][("20", "21", "30", "31").index(suffix)]
    return MODELS[group], allowed, domain, marker


runs = load("retrieval")
answers = load("answers")
assert len(runs) == 480 and len(answers) == 114
keys = sorted({r["id"] for r in runs})
assert len(keys) == 48
pairs = {}
for arm in "AB":
    rows = [r for r in runs if r["arm"] == arm]
    for key in keys:
        rr = [r for r in rows if r["id"] == key]
        assert sorted(r["rnd"] for r in rr) == list("01234")
        assert all(len({r[col] for r in rr}) == 1 for col in rr[0] if col not in
                   ("rnd", "local_ms", "exec_ms", "build_ms"))
        r = rr[0]
        model, intents, domain, pattern = label(key)
        assert r["expected"] == str(int(key.endswith("0")))
        assert r["models"] == model and r["language"] == "vi" and r["subs"] == "1"
        assert r["read"] == r["edit"] == r["shown"]
        assert (r["analysis_model_ms"] == "0") == (r["fast"] == "1")
        for field in ("origin", "rewrite"):
            q = r[field].lower()
            assert re.search(pattern, q) and model.lower() in q, (key, field, q)
        model_ms = float(r["analysis_model_ms"])
        analysis = model_ms + median(float(t["local_ms"]) for t in rr)
        pre = model_ms + median(sum(float(t[k]) for k in ("local_ms", "exec_ms", "build_ms")) for t in rr)
        pairs[key, arm] = dict(r, analysis_ms=analysis, pre_ms=pre,
                               correct=r["domain"] == domain and r["intent"] in intents)
    data = [pairs[k, arm] for k in keys]
    print(arm, "intent/domain", sum(r["correct"] for r in data), "fast", sum(int(r["fast"]) for r in data))
    print("analysis", stats(r["analysis_ms"] for r in data), "execution", stats(float(r["exec_ms"]) for r in rows))
    for name in ("retrieval", "reapproved", "regression", "stress", "collision"):
        group = [r for r in load(name) if r["arm"] == arm and r["rnd"] == "0"]
        assert len(group) == dict(retrieval=48, reapproved=48, regression=150, stress=24, collision=45)[name]
        assert all(r["wrong_read"] == r["wrong_edit"] == "0" for r in group)
        assert all(r["read"] == r["edit"] for r in group)
        print(name, "hits / positive / contrast", sum(int(r["read"]) for r in group),
              sum(int(r["expected"]) for r in group), sum(r["expected"] == "0" for r in group))
    hist = [r for r in load("history") if r["arm"] == arm]
    assert len(hist) == 36
    print("historical", sum(int(h["first_ok"]) for h in hist))
    if arm == "A":
        old = hist
    else:
        assert all(a == dict(b, arm="A") for a, b in zip(old, hist))

generated = {}
for a in answers:
    k, arm, n = a["id"], a["flag"], a["n"]
    assert (k, arm, n) not in generated
    pre = pairs[k, arm]["pre_ms"]
    generated[k, arm, n] = dict(first=pre + int(a["first"]), full=pre + int(a["ms"]),
                                gen=int(a["ms"]), tokens=int(a["output"]), prompt=a["src_hash"])
for n in "01":
    group = [k for k in keys if (k, "A", n) in generated]
    assert len(group) == (48 if n == "0" else 9)
    print("round", n, "faster B", [sum(generated[k, "B", n][m] < generated[k, "A", n][m]
                                          for k in group) for m in ("first", "full")])
    for arm in "AB":
        for name, subset in [("all", group), ("positive", [k for k in group if k.endswith("0")]),
                             ("contrast", [k for k in group if k.endswith("1")]),
                             ("fast", [k for k in group if pairs[k, "B"]["fast"] == "1"]),
                             ("fallback", [k for k in group if pairs[k, "B"]["fast"] == "0"])]:
            batch = [generated[k, arm, n] for k in subset]
            print(arm, name, len(batch), *(stats(x[m] for x in batch) for m in ("first", "full", "gen", "tokens")))
for k in keys:
    if pairs[k, "B"]["fast"] == "0":
        assert generated[k, "A", "0"]["prompt"] == generated[k, "B", "0"]["prompt"]
    if pairs[k, "A"]["read"] != pairs[k, "B"]["read"]:
        print("changed", k, pairs[k, "A"]["read"], pairs[k, "B"]["read"])
