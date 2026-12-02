"""Recover a ruled two-column key table from a raster-only PDF page.

Chỉ gói ảnh thử (`visual-build`) dùng, chạy sau build và không đổi đầu ra parse, nên
`processing_signature` của run CRM bỏ qua file này (`POST_BUILD_ONLY`).
"""
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from statistics import median

import pypdfium2 as pdfium


@lru_cache(maxsize=1)
def _crop_reader():
    from app.modules.doc_ingest.parse.figure_ocr import _engine

    return _engine()


def read_crop_text(path: Path, *, top_label: bool = False) -> str:
    """Read explicit key labels from a tight crop for which page OCR had no unique label."""
    import numpy as np
    from PIL import Image, ImageOps

    with Image.open(path) as source:
        # The original icon can be only ~100 px wide. Upscale and give the detector
        # a white margin without widening the source crop into surrounding symbols.
        image = source.convert("RGB")
        if top_label:
            image = image.crop((0, 0, image.width, image.height // 2))
        factor = max(1, 320 / max(image.size))
        image = image.resize(tuple(round(n * factor) for n in image.size), Image.Resampling.LANCZOS)
        image = ImageOps.expand(image, border=12 if top_label else 24, fill="white")
        data = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
        result = _crop_reader()(data, use_det=not top_label, use_cls=not top_label, use_rec=True)
    texts = getattr(result, "txts", None) or ()
    scores = getattr(result, "scores", None) or ()
    return " ".join(str(text) for text, score in zip(texts, scores, strict=True) if float(score) >= (.9 if top_label else .8))


def _runs(values):
    offset = 0
    for active, group in groupby(values):
        length = sum(1 for _ in group)
        if active:
            yield offset, offset + length
        offset += length


def _row_borders(pixels, width, height):
    lines = []
    for y in range(height):
        line = pixels[y * width:(y + 1) * width]
        if line.count(b"\x01") < width * .45:
            continue
        left, right = max(_runs(line), key=lambda span: span[1] - span[0])
        if right - left >= width * .45:
            lines.append((y, left, right))
    groups = []
    for y, left, right in lines:
        if groups and groups[-1][-1][0] + 1 == y:
            groups[-1].append((y, left, right))
        else:
            groups.append([(y, left, right)])
    # A dark header can share its bottom edge with the first data row.
    return [tuple(int(median(v)) for v in zip(*group)) if len(group) <= 5 else group[-1]
            for group in groups if len(group) <= 65]


def _table_bounds(lines, scale):
    if not lines:
        return None
    tolerance = round(3 * scale)
    same_width = [[other for other in lines if abs(other[1] - line[1]) <= tolerance
                   and abs(other[2] - line[2]) <= tolerance] for line in lines]
    best = max(same_width, key=len)
    if len(best) < 3 or any(b[0] - a[0] < 12 * scale for a, b in zip(best, best[1:])):
        return None
    return int(median(l[1] for l in best)), int(median(l[2] for l in best)), [l[0] for l in best]


def scan_key_rows(pdf, page_number):
    """Return verified row geometry and foreground boxes in PDF points."""
    scale = 2
    with pdfium.PdfDocument(pdf) as document:
        page = document[page_number - 1]
        try:
            if page.get_rotation():
                return []
            bitmap = page.render(scale=scale)
            try:
                image = bitmap.to_pil().convert("L")
            finally:
                bitmap.close()
        finally:
            page.close()
    width, height = image.size
    rules = image.point(lambda value: int(value < 145)).tobytes()
    bounds = _table_bounds(_row_borders(rules, width, height), scale)
    if bounds is None:
        return []
    left, right, borders = bounds
    ys = [y for top, bottom in zip(borders, borders[1:]) for y in range(top + 4, bottom - 4, 3)]
    dividers = list(_runs(sum(rules[y * width + x] for y in ys) >= len(ys) * .86
                          for x in range(left + 6, right - 6)))
    if len(dividers) != 1 or dividers[0][1] - dividers[0][0] > 5:
        return []
    split = left + 6 + sum(dividers[0]) // 2
    if min(split - left, right - split) < (right - left) * .18:
        return []
    # Pale key outlines must not be lost when the darker rules were located.
    pixels = image.point(lambda value: int(value < 235)).tobytes()
    rows = []
    for top, bottom in zip(borders, borders[1:]):
        inner_left, inner_right = left + 4, split - 4
        inner_top, inner_bottom = top + 4, bottom - 4
        if inner_left >= inner_right or inner_top >= inner_bottom:
            continue
        occupied = [sum(pixels[y * width + x] for y in range(inner_top, inner_bottom)) >= 2
                    for x in range(inner_left, inner_right)]
        spans = []
        for x0, x1 in _runs(occupied):
            if spans and x0 - spans[-1][1] < 4:
                spans[-1] = spans[-1][0], x1
            else:
                spans.append((x0, x1))
        keys = []
        for x0, x1 in spans:
            x0, x1 = x0 + inner_left, x1 + inner_left
            occupied_y = [y for y in range(inner_top, inner_bottom) if
                          pixels[y * width + x0:y * width + x1].count(b"\x01") >= 2]
            if x1 - x0 < 10 or len(occupied_y) < 10:
                continue
            if (x0 <= inner_left or x1 >= inner_right or occupied_y[0] <= inner_top
                    or occupied_y[-1] >= inner_bottom - 1):
                keys = []
                break
            keys.append(tuple(v / scale for v in (x0, occupied_y[0], x1, occupied_y[-1] + 1)))
        rows.append((tuple(v / scale for v in (left, top, split, right, bottom)), keys))
    return rows
