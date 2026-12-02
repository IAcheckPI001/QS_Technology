"""Build a public, isolated visual test corpus from a completed ingest run."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from app.modules.doc_ingest.build.loader import load_run
from app.modules.doc_ingest.build.render import row_line
from app.modules.doc_ingest.key_crops import TABLE_KEYS, extract_marks, find_key_rows, single_line, unique_marks
from app.modules.doc_ingest.key_crops import bounds as _box, inside as _inside
from app.modules.doc_ingest.manifest import find_manifest, load_manifest
from app.modules.doc_ingest.pipeline import CropRequest, load_objects
from app.modules.doc_ingest.schemas.chunk import DraftChunk

KEY_TOKEN = re.compile(r"[A-Z][A-Z0-9]{1,14}(?:[+-][A-Z0-9]+)?")
TECH_CODE = re.compile(r"(?:CN|X|Y|M)\d+|(?:FG|GND|COM)|\d+\s*V", re.I)
TOPICS = (
    (r"\b(front view|mat truoc|mt tru(?:o)?c)\b", "product_view", ("front",)),
    (r"\b(back view|rear view|m(?:a)?t sau)\b", "product_view", ("rear",)),
    (r"\b(side view|m(?:a)?t ben)\b", "product_view", ("side",)),
    (r"\b(dimensions?|mounting drawing|kich th(?:uoc|uc))\b", "dimension", ("dimension",)),
    (r"\b(power connection|power supply|power input|nguon cap|c(?:a)?p nguon|d(?:a)?u nguon|(?:ket noi|dau noi) nguon)\b", "wiring", ("power",)),
    (r"\b(pinout|pin assignment|connector pins|so do chan)\b", "pinout", ("pinout",)),
    (r"\b(wiring|connection diagram|d(?:a)?u day|so do (?:dau|ket noi))\b", "wiring", ("wiring",)),
    (r"\b(pulse timing|timing diagram|gian do xung)\b", "timing", ("timing",)),
    (r"\b(flowchart|sequence diagram|so do trinh tu)\b", "sequence", ("sequence",)),
    (r"\b(parameter screen|parameter settings|man hinh tham so)\b", "screenshot", ("parameter",)),
    (r"\b(interface screen|operation screen|man hinh (?:thao tac|chinh))\b", "screenshot", ("operation",)),
)


def _fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold().replace("đ", "d"))
    return " ".join("".join(char for char in text if not unicodedata.combining(char)).split())


def _classify(element, chunk, caption: str, labels: list[str]) -> tuple[str, tuple[str, ...], str]:
    if element.normalized_type == "watermark_candidate":
        return "watermark", (), "repeated_background_candidate"
    if caption and re.search(r"\b(outside box|packaging|packing)\b", caption, re.I):
        return "product_photo", ("packaging",), "caption"
    if not chunk.section_path and element.pdf_page_index <= 2:
        if element.bbox and element.bbox.y0 < 120:
            return "logo", (), "cover_header_candidate"
        return "cover", (), "front_matter_candidate"
    for pattern, kind, topics in TOPICS:
        if caption and re.search(pattern, _fold(caption)):
            return kind, topics, "linked_caption"
    # Descriptive headings may index a single picture. Multi-picture headings do not identify individual images.
    if len(chunk.assets) == 1:
        heading = _fold(" ".join(chunk.section_path[-1:]))
        for pattern, kind, topics in TOPICS:
            if re.search(pattern, heading):
                if kind in {"wiring", "pinout"} and not any(TECH_CODE.fullmatch(label) for label in labels):
                    if kind == "wiring" and chunk.chunk_type == "wiring" and topics == ("wiring",):
                        return kind, topics, "section_without_verified_labels"
                    break
                return kind, topics, "section_and_crop"
    if "repeated_image" in element.flags and not caption and not labels:
        return "unknown", (), "repeated_without_technical_context"
    if element.normalized_type == "screenshot":
        return "screenshot", (), "unresolved_screen_or_scanned_table"
    if caption and re.search(r"\b(controller|product)\b", caption, re.I):
        return "product_photo", ("appearance",), "caption"
    return "unknown", (), "unresolved_picture"


def _technical_label(label) -> bool:
    # Crop OCR vocabulary checks are helpful for lookup but do not verify readings off the diagram.
    return label.verified and label.source == "text_layer"


def _metadata(kind, topics, reason, caption, labels, bounds, *, row=None, table=None, needs_pixels=False):
    return {"kind": kind, "topics": list(topics), "evidence": reason, "caption": caption,
            "labels": labels, "bbox": list(bounds), "row_id": row, "table_id": table, "needs_pixels": needs_pixels}


def _stored_asset(src: Path, folder: Path, page: int, printed: int | None, visual: dict) -> dict:
    data = src.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"ảnh crop không phải PNG: {src.name}")
    digest = hashlib.sha256(data).hexdigest()
    dest = folder / f"{digest}.png"
    if not dest.exists():
        dest.write_bytes(data)
    return {"bucket": "flow-test-images", "path": digest, "page": page, "printed_page": printed, "visual": visual}


def _bitmaps(objects, page):
    return [b for b in objects.get(page, {}).get("bitmaps", []) if min(b["px_w"], b["px_h"]) > 2]


def _crop_request(key: str, page: int, images: list[dict]) -> CropRequest:
    boxes = [_box(b) for b in images]
    bounds = min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    scale = max(b["px_w"] / max(.1, b["x1"] - b["x0"]) for b in images)
    return CropRequest(key, page, bounds, scale)


def _row_index(run, table, segment_idx, objects):
    segment = table.segments[segment_idx]
    rows = []
    for row in table.rows:
        if row.segment != segment_idx or row.is_header or row.repeated_header:
            continue
        cells = {cell.col: cell for cell in row.cells}
        description = cells.get(1)
        if description and description.bbox and description.text.strip():
            rows.append((description.bbox.y0, row, cells))
    rows.sort(key=lambda item: item[0])
    bounds = _box(segment.bbox)
    column = table.columns[0]
    for i, (y, row, cells) in enumerate(rows):
        top = max(bounds[1], (rows[i - 1][0] + y) / 2) if i else bounds[1]
        end = min(bounds[3], (rows[i + 1][0] + y) / 2) if i + 1 < len(rows) else bounds[3]
        images = [b for b in _bitmaps(objects, segment.pdf_page_index)
                  if column.x_min <= (b["x0"] + b["x1"]) / 2 <= column.x_max
                  and top <= (b["y0"] + b["y1"]) / 2 < end and _inside(_box(b), bounds, 1)]
        cell = cells.get(0)
        labels = KEY_TOKEN.findall(cell.text) if cell and cell.text else []
        yield row, labels, images


def _recover_grid(element, children, objects):
    """Recover rows only when page vectors delimit a two-column grid with one description per row."""
    bounds = _box(element.bbox)
    page = element.pdf_page_index
    by_x: dict[float, set[float]] = defaultdict(set)
    for line in objects.get(page, {}).get("paths", []):
        x0, y0, x1, y1 = _box(line)
        if y1 - y0 <= 1 and x1 - x0 >= .5 * (bounds[2] - bounds[0]) and _inside(_box(line), bounds, .75):
            by_x[x0].add((y0 + y1) / 2)
    if not by_x:
        return []
    split = max(by_x, key=lambda x: len(by_x[x]))
    if split - bounds[0] < .18 * (bounds[2] - bounds[0]) or any(abs(x - split) > 1 for x in by_x):
        return []
    borders = sorted({y for ys in by_x.values() for y in ys})
    if len(borders) < 3 or abs(borders[0] - bounds[1]) > 2 or abs(borders[-1] - bounds[3]) > 2:
        return []
    recovered = []
    for top, bottom in zip(borders, borders[1:]):
        right, left = (split, top, bounds[2], bottom), (bounds[0], top, split, bottom)
        texts = [child.text for child in children if child.normalized_type == "figure_text"
                 and child.text and child.bbox and _inside(_box(child.bbox), right, .75)]
        images = [b for b in _bitmaps(objects, page) if _inside(_box(b), left, .75)]
        if len(texts) != 1 or not images:
            return []
        recovered.append((texts[0], images))
    return recovered


def _build_key_records(run, chunks, objects, pdf, output, printed_pages, review, manifest):
    from dataclasses import replace

    from app.modules.doc_ingest.parse.docling_runner import render_crops
    from app.modules.doc_ingest.parse.key_scan import read_crop_text, scan_key_rows

    def read_description(page, box):
        label = f"key-description-p{page:03d}-y{round(box[1] * 10)}"
        results = render_crops(pdf, [CropRequest(label, page, box, 3.0)], output)
        return read_crop_text(output / results[label]["original_path"]) if label in results else ""

    eligible = [chunk for chunk in chunks if chunk.chunk_role != "parent" and chunk.audience == "public"
                and (chunk.applies_to_models or chunk.product_models) == list(manifest.product_models)
                and any(TABLE_KEYS.search(part) for part in chunk.section_path)]
    scopes = {(page, tuple(chunk.section_path)) for chunk in eligible
              for page in range(chunk.page_start, chunk.page_end + 1) if page not in manifest.exclude_pages}
    excluded = tuple(prefix.strip() for prefix in manifest.exclude_sections if prefix.strip())
    scoped = replace(run, elements=[element for element in run.elements
                                    if (element.pdf_page_index, tuple(element.section_path)) in scopes
                                    and not any(part.startswith(excluded) for part in element.section_path)])
    rows = list(find_key_rows(scoped, objects, lambda page: scan_key_rows(pdf, page), review, read_description))
    ocr_requests, labels_by_row = [], []
    for index, row in enumerate(rows):
        marks = [extract_marks(" ".join(label)) for label in row.labels]
        labels_by_row.append(marks)
        can_read = bool(re.search(r"\b(percent|override|overide|scroll page|extension feature|phan tram|cuon trang)\b",
                                  _fold(row.description)))
        if single_line(row) and (can_read or any(marks)):
            for part, box in enumerate(row.images):
                if len(marks[part]) != 1:
                    ocr_requests.append((index, part, row.request(f"key-ocr-p{row.page:03d}-r{index:03d}-{part}", (box,))))
    if ocr_requests:
        rendered = render_crops(pdf, [req for _, _, req in ocr_requests], output)
        for index, part, req in ocr_requests:
            item = rendered.get(req.element_id)
            if item is not None:
                path = output / item["original_path"]
                marks = extract_marks(read_crop_text(path))
                if not marks and re.search(r"\b(percent|phan tram)\b", _fold(rows[index].description)):
                    text = read_crop_text(path, top_label=True)
                    if re.fullmatch(r"[+\-−]?\d+\s*%", text):
                        marks = extract_marks(text)
                labels_by_row[index][part] = marks

    plan = []
    for index, (row, marks) in enumerate(zip(rows, labels_by_row, strict=True)):
        row_key = f"key-p{row.page:03d}-r{index:03d}"
        labels = unique_marks(marks) if single_line(row) else []
        signed_adjustment = re.search(r"\b(spindle speed|feedrate|jog speed)\b", _fold(row.description))
        if (signed_adjustment and len(labels) == 3 and "100%" in labels
                and not {mark[:1] for mark in labels if mark != "100%"} == {"+", "-"}):
            labels = []
        if labels:
            for part, (box, label) in enumerate(zip(row.images, labels, strict=True), 1):
                plan.append((row, row.request(f"{row_key}-k{part}", (box,)), [label], "key_icon",
                             "distinct_key_labels"))
        elif len(row.images) == 1 and not re.search(
                r"\b(axis direction selection|movement (?:&|and) selection|scroll page up and down|feature buttons)\b",
                _fold(row.description)):
            label = " ".join(row.labels[0])
            plan.append((row, row.request(row_key, row.images), [label] if label else [], "key_icon",
                         "one_key_in_row"))
        else:
            plan.append((row, row.request(row_key, row.images), [], "key_group", "key_group_kept"))
        review.append({"key": row_key, "page": row.page, "reason": plan[-1][-1], "candidates": len(row.images),
                       "description": row.description, "row_bbox": list(row.bbox)})

    rendered = render_crops(pdf, [req for _, req, _, _, _ in plan], output)
    records = []
    for row, req, labels, kind, reason in plan:
        item = rendered.get(req.element_id)
        if item is None:
            review.append({"key": req.element_id, "reason": "crop_not_rendered"})
            continue
        leaf_keys = [chunk.chunk_key for chunk in eligible
                     if row.table_id and chunk.logical_table_id == row.table_id and row.row_id in chunk.row_ids]
        # A row with no uniquely identified leaf is still citable at the PDF page.
        chunk_key = leaf_keys[0] if len(leaf_keys) == 1 else None
        content = f"{labels[0]} — {row.description}" if labels else row.description
        metadata = _metadata(kind, ("keys",), row.source, row.description, labels, req.crop,
                             row=row.row_id or req.element_id.rsplit("-k", 1)[0],
                             table=row.table_id)
        printed = printed_pages.get(req.page)
        asset = _stored_asset(output / item["original_path"], output / "images", req.page,
                              int(printed) if printed and printed.isdecimal() else None, metadata)
        query_terms = labels if reason == "distinct_key_labels" else ([row.description] if kind == "key_group" else [])
        named_control = next((name for name in ("spindle", "magazine", "conveyor", "handwheel")
                              if re.search(rf"\b{name}\b", _fold(row.description))), None)
        records.append({"key": req.element_id, "chunk_key": chunk_key, "section_path": row.section,
                        "title": content, "content": content, "page": req.page, "asset": asset,
                        "reviewed": {"audit_id": req.element_id, "description": content,
                                     "source": f"{run.report.doc_id}:{run.report.run_id}:pdf:{req.page}:bbox:{req.crop}",
                                     "aliases": labels, "query_terms": query_terms,
                                     "codes": [label.casefold() for label in labels if re.fullmatch(r"X\d+", label)],
                                     "object": named_control}})
    return records


def build_visual_corpus(run_dir: Path, pdf: Path, out: Path, *, key_crops: bool = False,
                        manifest_path: Path | None = None) -> Path:
    from app.modules.doc_ingest.parse.docling_runner import render_crops

    run = load_run(run_dir)
    manifest = load_manifest(manifest_path) if manifest_path else find_manifest(run.report.doc_id)
    if (not manifest or manifest.audience != "public" or
            manifest_path is not None and run.report.doc_id not in {manifest.doc_id, *manifest.run_doc_ids}):
        raise ValueError("gói ảnh thử yêu cầu manifest tài liệu kỹ thuật public")
    with pdf.open("rb") as handle:
        sha = hashlib.file_digest(handle, "sha256").hexdigest()
    if run.report.source.pdf_sha256 != sha:
        raise ValueError("PDF không trùng SHA-256 trong run")
    chunks = [DraftChunk.model_validate_json(line) for line in
              (run_dir / "build/chunks.jsonl").read_text(encoding="utf-8").splitlines() if line]
    elements = {e.element_id: e for e in run.elements}
    children: dict[str, list] = defaultdict(list)
    for e in run.elements:
        if e.parent_element_id:
            children[e.parent_element_id].append(e)
    objects = load_objects(run_dir / "raw", sorted({e.pdf_page_index for e in run.elements}))
    output = out / manifest.doc_id
    images_dir = output / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    records, review, pending = [], [], []

    def record(chunk, key, content, page, asset):
        records.append({"key": key, "chunk_key": chunk.chunk_key, "section_path": chunk.section_path,
                        "title": chunk.section_title, "content": content, "page": page, "asset": asset})

    for chunk in chunks:
        # Gói ảnh phục vụ cả Website: chỉ nhận chunk public, kể cả khi chạy tay không có cờ.
        if chunk.chunk_role == "parent" or chunk.audience != "public":
            continue
        models = chunk.applies_to_models or chunk.product_models
        if models != list(manifest.product_models) or len(models) != 1:
            review.append({"key": chunk.chunk_key, "reason": "ambiguous_model_applicability"})
            continue
        key_table = any(TABLE_KEYS.search(p) for p in chunk.section_path)
        if key_table and key_crops:
            continue
        if chunk.logical_table_id in run.tables:
            review.append({"key": chunk.chunk_key, "kind": "structured_table", "page": chunk.page_start,
                           "reason": "normalized_table"})
        if key_table and chunk.logical_table_id in run.tables:
            table = run.tables[chunk.logical_table_id]
            if len(table.columns) == 2:
                for idx, segment in enumerate(table.segments):
                    for row, labels, hits in _row_index(run, table, idx, objects):
                        if row.row_id not in chunk.row_ids:
                            continue
                        key = f"{segment.element_id}-{row.row_id}"
                        if len(hits) != 1:
                            review.append({"key": key, "reason": "table_row_image_ambiguous", "candidates": len(hits)})
                            continue
                        req = _crop_request(key, segment.pdf_page_index, hits)
                        visual = _metadata("key_icon", ("keys",), "row_geometry", "", labels, req.crop,
                                           row=row.row_id, table=table.logical_table_id)
                        pending.append((chunk, req, row_line(table, row), visual))
        for asset in chunk.assets:
            element = elements[asset.element_id]
            if not asset.local_path or not element.bbox:
                review.append({"key": asset.element_id, "reason": "missing_crop"})
                continue
            if key_table:
                recovered = (_recover_grid(element, children[element.element_id], objects)
                             if element.bbox.x1 - element.bbox.x0 > 300
                             and not any(t.pdf_page_index == asset.page for table in run.tables.values()
                                         for t in table.segments) else [])
                for idx, (description, hits) in enumerate(recovered, start=1):
                    req = _crop_request(f"{element.element_id}-grid-r{idx}", asset.page, hits)
                    visual = _metadata("key_icon", ("keys",), "verified_grid_geometry", "", [], req.crop,
                                       row=f"r{idx}", table=f"{element.element_id}-grid")
                    pending.append((chunk, req, description, visual))
                if not recovered:
                    review.append({"key": asset.element_id, "reason": "table_picture_kept_for_review"})
                continue
            label_values = [label.text for label in chunk.figure_labels
                            if label.element_id == asset.element_id and _technical_label(label)]
            caption = elements.get(element.caption_element_id)
            text = caption.text or "" if caption else ""
            port = re.fullmatch(r"CN\s*\d+", text.strip(), re.I)
            if port and caption and caption.bbox and _inside(_box(caption.bbox), _box(element.image.crop_bbox if element.image else element.bbox)):
                label_values = list(dict.fromkeys([*label_values, port[0]]))
                text = ""
            kind, topics, reason = _classify(element, chunk, text, label_values)
            review.append({"key": asset.element_id, "kind": kind, "reason": reason, "page": asset.page})
            if not topics:
                continue
            box = element.image.crop_bbox if element.image else element.bbox
            visual = _metadata(kind, topics, reason, text, label_values, _box(box),
                               needs_pixels=kind in {"dimension", "wiring", "pinout", "timing", "sequence"}
                               and reason != "section_without_verified_labels")
            # A chunk may hold unrelated images and snippets. Send only the caption or section name for this asset.
            stored = _stored_asset(run_dir / asset.local_path, images_dir, asset.page, asset.printed_page, visual)
            record(chunk, asset.element_id, text or chunk.section_title, asset.page, stored)

    prefix = {e.pdf_page_index: e.printed_page.value for e in run.elements if e.printed_page.value}
    if key_crops and len(manifest.product_models) == 1:
        records.extend(_build_key_records(run, chunks, objects, pdf, output, prefix, review, manifest))
    rendered = render_crops(pdf, [req for _, req, _, _ in pending], output)
    for chunk, req, content, visual in pending:
        item = rendered.get(req.element_id)
        if item is None:
            review.append({"key": req.element_id, "reason": "crop_not_rendered"})
            continue
        printed = prefix.get(req.page)
        asset = _stored_asset(output / item["original_path"], images_dir, req.page,
                              int(printed) if printed and printed.isdecimal() else None, visual)
        record(chunk, req.element_id, content, req.page, asset)

    payload = {"version": 1, "doc_id": manifest.doc_id, "source_run": run_dir.resolve().name, "pdf_sha256": sha,
               "audience": "public", "models": list(manifest.product_models),
               "chunks": list({item["key"]: item for item in records}.values())}
    target = output / "visual.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    report = {"selected": dict(Counter(c["asset"]["visual"]["kind"] for c in records)), "decisions": review}
    (output / "visual-review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return target
