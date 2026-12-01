import json
from pathlib import Path

from app.modules.doc_ingest.report.run_diff import compare_runs, write_comparison


def _run(tmp: Path, name: str, *, text: str = "| COORD | Coordinate page |",
         image: bytes | None = None, pixels: bytes = b"same page",
         bitmaps: list | None = None, flags: list | None = None) -> Path:
    path = tmp / name
    (path / "build").mkdir(parents=True)
    (path / "pages").mkdir()
    (path / "pages/p001.png").write_bytes(pixels)
    (path / "raw").mkdir()
    (path / "raw/p001.objects.json").write_text(json.dumps({"bitmaps": bitmaps or [], "paths": []}))
    (path / "raw/p001.words.json").write_text(json.dumps([{"text": text}]))
    assets = []
    if image is not None:
        crop = path / "normalized/images/key/original.png"
        crop.parent.mkdir(parents=True)
        crop.write_bytes(image)
        assets = [{"path": "manual/key.png"}]
    row = {
        "chunk_key": name, "chunk_type": "table", "chunk_role": "standalone",
        "section_path": ["1.4 FUNCTION KEYS"], "page_start": 1, "page_end": 1,
        "content": text, "embed_text": text, "metadata": {"row_ids": ["r1"], "flags": flags or []},
        "assets": assets,
    }
    (path / "build/doc_chunks_v2.jsonl").write_text(json.dumps(row) + "\n")
    return path


def test_report_pairs_rows_across_chunk_key_changes(tmp_path):
    old = _run(tmp_path, "B0001")
    same = _run(tmp_path, "B0003")
    report = compare_runs(old, same)
    assert report["counts"] == {"unchanged": 1} and report["embedding_inputs_reusable"] == 1
    new = _run(tmp_path, "B0004", text="| COORD | Program page |")
    report = compare_runs(old, new)
    [change] = report["changes"]
    assert report["requires_review"] and change["status"] == "content_changed"
    assert change["after"]["rows"] == ["r1"]
    assert "+| COORD | Program page |" in change["diff"]
    assert change["changed_table_rows"][0]["after"] == [("r1", "| COORD | Program page |")]
    assert write_comparison(report, tmp_path / "output").is_file()


def test_report_separates_images_and_presentation(tmp_path):
    baseline = _run(tmp_path, "before", image=b"diagram1")
    changed = _run(tmp_path, "after", image=b"diagram2")
    assert compare_runs(baseline, changed)["counts"] == {"evidence_changed": 1}
    baseline = _run(tmp_path, "font-before", pixels=b"font1")
    changed = _run(tmp_path, "font-after", pixels=b"font2")
    assert compare_runs(baseline, changed)["counts"] == {"presentation_candidate": 1}
    scanned = _run(tmp_path, "scan", pixels=b"font2", bitmaps=[{}], flags=["ocr_page"])
    assert compare_runs(baseline, scanned)["counts"] == {"unverified": 1}
