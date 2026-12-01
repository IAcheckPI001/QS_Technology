"""So hai lần trích xuất theo mục, nội dung và bằng chứng nguồn."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher, unified_diff
from pathlib import Path
from functools import lru_cache

from app.modules.doc_ingest.sources.crm.lock import write_atomic


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _data(run: Path) -> list[dict]:
    export = run / "build/doc_chunks_v2.jsonl"
    if export.is_file():
        return _rows(export)
    # run_only có kết quả chuẩn hóa, chưa có chunk. Báo cáo ở cấp phần tử.
    tables = defaultdict(list)
    for table in _rows(run / "normalized/tables.jsonl"):
        for row in table["rows"]:
            tables[(table["logical_table_id"], row["segment"])].append(
                "| " + " | ".join(cell["text"] for cell in row["cells"]) + " |")
    rows = []
    for element in _rows(run / "normalized/elements.jsonl"):
        if element["normalized_type"] in ("furniture", "watermark_candidate") or element.get("duplicate_of"):
            continue
        image = element.get("image") or {}
        page = element["pdf_page_index"]
        table_ref = element.get("table_ref") or {}
        table_content = "\n".join(tables[(table_ref.get("logical_table_id"), table_ref.get("segment_index"))])
        rows.append({"chunk_key": element["element_id"], "chunk_role": "element",
                     "chunk_type": element["normalized_type"], "section_path": element.get("section_path", []),
                     "page_start": page, "page_end": page, "content": table_content or element.get("text") or "",
                     "metadata": {"locations": [element.get("bbox")], "flags": element.get("flags") or []},
                     "assets": [{"local_path": image["original_path"]}] if image.get("original_path") else []})
    return rows


def _normalized(text: str) -> str:
    # Giữ dòng, dấu, mã và cột. Khi xuống dòng gây mơ hồ thì duyệt lại.
    return "\n".join(" ".join(line.split()) for line in unicodedata.normalize("NFC", text).splitlines())


def _group(row: dict) -> tuple:
    return (tuple(row["section_path"]), row["chunk_type"], row["chunk_role"])


@lru_cache(maxsize=1024)
def _digest(path: Path) -> str | None:
    if not path.is_file():
        return None
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _pages(row: dict) -> range:
    start, end = row.get("page_start"), row.get("page_end")
    return range(start, (end or start) + 1) if start else range(0)


def _evidence(run: Path, row: dict) -> tuple[str | None, ...]:
    return tuple(_digest(run / (asset.get("local_path") or
                                  f"normalized/images/{Path(asset['path']).stem}/original.png"))
                 for asset in row.get("assets", []))


def _page_change(old_run: Path, old: dict, new_run: Path, new: dict) -> str:
    pairs = list(zip(_pages(old), _pages(new)))
    if not pairs or len(_pages(old)) != len(_pages(new)):
        return "unknown"
    snapshots = [(base, page, _digest(base / f"pages/p{page:03}.png"))
                 for a, b in pairs for base, page in ((old_run, a), (new_run, b))]
    if any(digest is None for _, _, digest in snapshots):
        return "unknown"
    if all(a[2] == b[2] for a, b in zip(snapshots[::2], snapshots[1::2])):
        return "same"
    if any(flag.startswith("ocr_") for row in (old, new) for flag in row["metadata"].get("flags", [])):
        return "unknown"
    # Chỉ đề xuất đổi trình bày nếu không có bitmap/nét vector trên các trang đã đổi.
    for a, b in zip(snapshots[::2], snapshots[1::2]):
        if a[2] == b[2]:
            continue
        for run, page, _ in (a, b):
            objects = run / f"raw/p{page:03}.objects.json"
            words = run / f"raw/p{page:03}.words.json"
            if not objects.is_file() or not words.is_file():
                return "unknown"
            layout = json.loads(objects.read_text(encoding="utf-8"))
            text = json.loads(words.read_text(encoding="utf-8"))
            if layout.get("bitmaps") or layout.get("paths") or not text:
                return "unknown"
    return "presentation_candidate"


def _reference(row: dict) -> dict:
    return {"key": row["chunk_key"], "section": row["section_path"], "role": row["chunk_role"],
            "pages": list(_pages(row)), "rows": row["metadata"].get("row_ids", []),
            "locations": row["metadata"].get("locations", []), "assets": row.get("assets", []),
            "content": row["content"]}


def _changed_table_rows(old: dict, new: dict) -> list[dict]:
    def table_rows(ref: dict) -> list[tuple[str, str]]:
        lines = [line for line in ref["content"].splitlines() if line.startswith("|")]
        if len(lines) == len(ref["rows"]) + 2 and all(ch in "|:- " for ch in lines[1]):
            lines = lines[2:]
        return list(zip(ref["rows"], lines)) if len(lines) == len(ref["rows"]) else []

    left, right = table_rows(old), table_rows(new)
    if not left or not right:
        return []
    matcher = SequenceMatcher(None, [_normalized(text) for _, text in left],
                              [_normalized(text) for _, text in right], autojunk=False)
    return [{"operation": op, "before": left[i:j], "after": right[k:l]}
            for op, i, j, k, l in matcher.get_opcodes() if op != "equal"]


def _paired(old_run: Path, old: dict, new_run: Path, new: dict) -> dict:
    before, after = _reference(old), _reference(new)
    delta = list(unified_diff(old["content"].splitlines(), new["content"].splitlines(),
                              fromfile=before["key"], tofile=after["key"], lineterm=""))
    left, right = _evidence(old_run, old), _evidence(new_run, new)
    status = "unchanged"
    if _normalized(old["content"]) != _normalized(new["content"]):
        status = "content_changed"
    elif (None in left or None in right
          or (not left and not right and old["chunk_type"] in ("figure", "picture", "screenshot"))):
        status = "unverified"
    elif left != right:
        status = "evidence_changed"
    else:
        pages = _page_change(old_run, old, new_run, new)
        if pages == "unknown":
            status = "unverified"
        elif (pages == "presentation_candidate" or delta
              or before["pages"] != after["pages"] or before["locations"] != after["locations"]):
            status = "presentation_candidate"
    return {"status": status, "before": before, "after": after, "diff": delta,
            "changed_table_rows": _changed_table_rows(before, after) if status == "content_changed" else [],
            "embedding_input_reusable": (bool(new.get("embed_text")) and new["chunk_role"] != "parent"
                                         and old.get("embed_text") == new["embed_text"])}


def compare_runs(old_run: Path, new_run: Path) -> dict:
    _digest.cache_clear()
    old_groups, new_groups = defaultdict(list), defaultdict(list)
    for row in _data(old_run):
        old_groups[_group(row)].append(row)
    for row in _data(new_run):
        new_groups[_group(row)].append(row)
    changes = []
    for group in dict.fromkeys((*old_groups, *new_groups)):
        old_rows, new_rows = old_groups[group], new_groups[group]
        a = Counter(_normalized(row["content"]) for row in old_rows)
        b = Counter(_normalized(row["content"]) for row in new_rows)
        exact = {_normalized(row["content"]): row for row in old_rows
                 if a[_normalized(row["content"])] == b[_normalized(row["content"])] == 1}
        left = [row for row in old_rows if _normalized(row["content"]) not in exact]
        right = []
        for row in new_rows:
            old = exact.get(_normalized(row["content"]))
            if old is None:
                right.append(row)
            else:
                changes.append(_paired(old_run, old, new_run, row))
        if len(left) == len(right) == 1:
            changes.append(_paired(old_run, left[0], new_run, right[0]))
        elif left and right:
            changes.append({"status": "ambiguous", "before": [_reference(row) for row in left],
                            "after": [_reference(row) for row in right]})
        else:
            changes.extend({"status": "removed", "before": _reference(row), "after": None} for row in left)
            changes.extend({"status": "added", "before": None, "after": _reference(row)} for row in right)
    counts = dict(Counter(change["status"] for change in changes))
    return {"old_run": str(old_run), "new_run": str(new_run), "counts": counts,
            "requires_review": any(status != "unchanged" for status in counts),
            "embedding_inputs_reusable": sum(bool(change.get("embedding_input_reusable")) for change in changes),
            "changes": changes}


def write_comparison(report: dict, out: Path) -> Path:
    write_atomic(out / "diff.json", json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
    lines = ["# Đối chiếu tài liệu", "", f"- Run trước: `{report['old_run']}`",
             f"- Run mới: `{report['new_run']}`", f"- Cần duyệt: {report['requires_review']}", "",
             *[f"- `{status}`: {count}" for status, count in report["counts"].items()], ""]
    for change in report["changes"]:
        if change["status"] == "unchanged":
            continue
        lines.append(f"## {change['status']}")
        for field, label in (("before", "Trước"), ("after", "Sau")):
            refs = change[field]
            for ref in refs if isinstance(refs, list) else [refs] if refs else []:
                lines.extend([f"- {label}: `{ref['key']}` · {' › '.join(ref['section'])} · "
                              f"trang {', '.join(map(str, ref['pages']))} · dòng {', '.join(ref['rows']) or '—'}"])
        if change.get("diff"):
            lines.extend(["", "~"*4 + "diff", *change["diff"], "~"*4])
        for row in change.get("changed_table_rows", []):
            old_rows = ", ".join(key for key, _ in row["before"]) or "—"
            new_rows = ", ".join(key for key, _ in row["after"]) or "—"
            lines.append(f"- Dòng đổi ({row['operation']}): {old_rows} → {new_rows}")
        lines.append("")
    write_atomic(out / "diff.md", "\n".join(lines).encode("utf-8"))
    return out / "diff.md"
