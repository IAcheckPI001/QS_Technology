"""Find image regions within independently verified rows of a function-key table."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from statistics import median

from app.modules.doc_ingest.normalize.docling_reader import to_topleft
from app.modules.doc_ingest.pipeline import CropRequest

TABLE_KEYS = re.compile(r"\b(function keys|key functions|ph[ií]m ch[uứ]c n[aă]ng)\b", re.I)
MARK = re.compile(r"\bpage\s+(?:up|down)\b|(?<![\w+-])[+-]?\d+\s*%|(?<!\w)[x×]\s*\d+\b|\baux\d+\b", re.I)
Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class KeyRow:
    page: int
    section: list[str]
    bbox: Box
    description: str
    images: tuple[Box, ...]
    labels: tuple[tuple[str, ...], ...]
    source: str
    table_id: str | None = None
    row_id: str | None = None

    def request(self, key: str, boxes: tuple[Box, ...]) -> CropRequest:
        left, top, right, bottom = (min(b[0] for b in boxes), min(b[1] for b in boxes),
                                    max(b[2] for b in boxes), max(b[3] for b in boxes))
        return CropRequest(key, self.page, tuple(round(v, 3) for v in (left, top, right, bottom)), 3.0)


@dataclass(frozen=True)
class RawText:
    bbox: Box
    text: str


def bounds(item) -> Box:
    values = item if isinstance(item, dict) else item.model_dump()
    return values["x0"], values["y0"], values["x1"], values["y1"]


def inside(box: Box, region: Box, tolerance: float = 0.0) -> bool:
    return (box[0] >= region[0] - tolerance and box[1] >= region[1] - tolerance
            and box[2] <= region[2] + tolerance and box[3] <= region[3] + tolerance)


def intersect(a: Box, b: Box) -> bool:
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def vector_rows(paths):
    """Match paired horizontal rules with the same outer edges and column divider."""
    bands = sorted((b for path in paths if (b := bounds(path))[2] - b[0] >= 45 and b[3] - b[1] <= 2),
                   key=lambda box: box[1])
    families: list[list[tuple[float, float, float, float]]] = []
    for index, first in enumerate(bands):
        for second in bands[index + 1:]:
            if second[1] - first[1] > 1.5:
                break
            left, right = sorted((first, second), key=lambda box: box[0])
            divider = (left[2] + right[0]) / 2
            width = right[2] - left[0]
            if abs(left[2] - right[0]) > 3 or width < 150 or min(divider - left[0], right[2] - divider) < width * .18:
                continue
            geometry = left[0], divider, right[2], (left[1] + left[3] + right[1] + right[3]) / 4
            family = next((group for group in families if all(abs(a - b) <= 2.5
                                                              for a, b in zip(group[0][:3], geometry[:3]))), None)
            if family is None:
                families.append([geometry])
            else:
                family.append(geometry)
    if not families:
        return []
    dominant = max(families, key=len)
    if len(dominant) < 3 or sum(len(family) == len(dominant) for family in families) != 1:
        return []
    left, split, right = (median(d[i] for d in dominant) for i in range(3))
    separators = []
    for y in sorted(d[3] for d in dominant):
        if not separators or y - separators[-1] > 2:
            separators.append(y)
    return [(left, top, split, right, bottom) for top, bottom in zip(separators, separators[1:])
            if bottom - top >= 12]


def _texts(elements, box):
    accepted = []
    for element in elements:
        if element.text and element.bbox:
            position = element.bbox if isinstance(element, RawText) else bounds(element.bbox)
            if inside(position, box, .4):
                accepted.append((round(position[1] / 3), position[0], " ".join(element.text.split())))
    return tuple(dict.fromkeys(text for _, _, text in sorted(accepted)))


def _page_text(run, page):
    path = run.run_dir / "raw" / f"p{page:03d}.docling.json"
    if not path.is_file():
        return []
    parsed = json.loads(path.read_text(encoding="utf-8"))
    height = parsed["pages"][str(page)]["size"]["height"]
    return [RawText(bounds(to_topleft(prov["bbox"], height).as_dict()), item["text"])
            for item in parsed.get("texts", []) if item.get("text") and item.get("content_layer") != "furniture"
            for prov in item.get("prov", []) if prov.get("page_no") == page and prov.get("bbox")]


def _table_rows(run):
    rows = defaultdict(list)
    for table in run.tables.values():
        if len(table.columns) != 2:
            continue
        for row in table.rows:
            if row.is_header or row.repeated_header:
                continue
            cell = next((cell for cell in row.cells if cell.col == 1 and cell.text and cell.bbox), None)
            if cell:
                rows[table.segments[row.segment].pdf_page_index].append((table.logical_table_id, row.row_id, cell))
    return rows


def find_key_rows(run, objects, scan, decisions, read_description=None):
    """Use page-scoped section evidence, row boundaries and a uniquely attributable description."""
    pages = defaultdict(list)
    for element in run.elements:
        if element.content_layer == "body" and any(TABLE_KEYS.search(label) for label in element.section_path):
            pages[element.pdf_page_index].append(element)

    logical = _table_rows(run)
    for page, elements in pages.items():
        page_words = _page_text(run, page)
        scoped_section = next(element.section_path for element in elements).copy()
        raw = objects.get(page, {})
        bitmaps = sorted({bounds(bitmap) for bitmap in raw.get("bitmaps", []) if
                          min(bitmap["px_w"], bitmap["px_h"]) > 2})
        rows = vector_rows(raw.get("paths", []))
        if rows:
            source = "key_table_pdf_bitmap"
            tagged_rows = [(row, [box for box in bitmaps if intersect(box, (row[0], row[1], row[2], row[4]))])
                           for row in rows]
        else:
            source = "key_table_scan_grid"
            tagged_rows = scan(page)
        if not tagged_rows:
            decisions.append({"page": page, "reason": "key_table_grid_unverified"})
        for left_top_right, candidates in tagged_rows:
            left, top, split, right, bottom = left_top_right
            icon_cell, description_cell = (left, top, split, bottom), (split, top, right, bottom)
            if not all(inside(b, icon_cell, .2) for b in candidates):
                decisions.append({"page": page, "bbox": list(icon_cell), "reason": "key_row_crosses_boundary"})
                continue
            cells = [(table, row, cell) for table, row, cell in logical[page]
                     if inside(bounds(cell.bbox), description_cell, .7)]
            words = _texts(elements, description_cell) or _texts(page_words, description_cell)
            description = " ".join(words) or (cells[0][2].text if len(cells) == 1 else "")
            if not description and candidates and read_description is not None:
                box = (split + 2, top + 2, right - 2, bottom - 2)
                description = read_description(page, box).strip()
                if description:
                    decisions.append({"page": page, "bbox": list(box), "reason": "key_description_from_right_cell"})
            if not description or len(cells) > 1:
                decisions.append({"page": page, "bbox": list(icon_cell), "reason": "key_row_needs_review"})
                continue
            if re.fullmatch(r"(?i)(astro\s+)?[a-zA-Z0-9-]+", description) and (
                    re.match(r"(?i)^astro\b", description) or _texts(elements, icon_cell) == ("MODEL",)):
                continue
            if not candidates:
                decisions.append({"page": page, "bbox": list(icon_cell), "reason": "key_row_no_verifiable_image"})
                continue
            keys = tuple(sorted(candidates))
            anchor = cells[0][:2] if cells else (None, None)
            yield KeyRow(page, scoped_section, icon_cell, description, keys,
                         tuple(_texts(elements, box) or _texts(page_words, box) for box in keys), source, *anchor)


def extract_marks(text: str) -> tuple[str, ...]:
    text = text.replace("−", "-").replace("＋", "+")
    return tuple(dict.fromkeys(re.sub(r"\s+(?=[\d%])", "", " ".join(m.split())).upper().replace("×", "X")
                               for m in MARK.findall(text)))


def single_line(row: KeyRow) -> bool:
    """Independent icons must be horizontally separated and aligned in one line."""
    return (2 <= len(row.images) <= 6
            and all(not intersect(a, b) for a, b in combinations(row.images, 2))
            and all(a[2] <= b[0] and min(a[3], b[3]) > max(a[1], b[1])
                    for a, b in zip(row.images, row.images[1:])))


def unique_marks(labels: list[tuple[str, ...]]) -> list[str]:
    if not labels or any(len(label) != 1 for label in labels):
        return []
    marks = [label[0] for label in labels]
    return marks if len(set(marks)) == len(marks) else []
