from types import SimpleNamespace

import pytest

from app.modules.doc_ingest.key_crops import extract_marks, find_key_rows, single_line, unique_marks
from app.modules.doc_ingest.schemas.normalized import Box
from app.modules.doc_ingest.visual_assets import _classify, _recover_grid


def test_function_key_rows_separate_neighbors_and_do_not_take_other_section(tmp_path):
    def box(x0, y0, x1, y1):
        return {"x0": x0, "y0": y0, "x1": x1, "y1": y1}

    def text(page, section, value, region):
        return SimpleNamespace(pdf_page_index=page, content_layer="body", section_path=[section],
                               text=value, bbox=SimpleNamespace(model_dump=lambda: region))

    elements = [text(1, "1.4 FUNCTION KEYS", "Scroll page up and down", box(127, 31, 214, 41)),
                text(1, "1.4 FUNCTION KEYS", "Page Up", box(34, 30, 52, 40)),
                text(1, "1.4 FUNCTION KEYS", "Page Down", box(57, 30, 77, 40)),
                text(1, "1.4 FUNCTION KEYS", "Cycle start", box(127, 75, 165, 85)),
                text(2, "1.5 Electrical", "Wiring", box(130, 31, 150, 41))]
    lines = [box(x0, y, x1, y + .4) for y in (20, 60, 100) for x0, x1 in ((10, 119), (120, 289))]
    bitmaps = [{**b, "px_w": 90, "px_h": 90} for b in (box(30,24,53,47), box(56,24,79,47), box(30,70,53,94))]
    objects = {i: {"paths": lines, "bitmaps": bitmaps} for i in (1, 2)}
    decisions = []
    run = SimpleNamespace(elements=elements, tables={}, run_dir=tmp_path)
    page_turn, cycle = find_key_rows(run, objects, lambda _: [], decisions)
    assert page_turn.bbox == (10, 20.2, 119.5, 60.2)
    assert single_line(page_turn)
    assert unique_marks([extract_marks(" ".join(label)) for label in page_turn.labels]) == ["PAGE UP", "PAGE DOWN"]
    assert page_turn.request("one", (page_turn.images[0],)).crop == (30, 24, 53, 47)
    assert cycle.description == "Cycle start" and cycle.page == 1
    assert not decisions


def test_conflicting_or_partial_marks_keep_the_group():
    assert extract_marks("−10%  +10%  ×100") == ("-10%", "+10%", "X100")
    assert unique_marks([("-10%",), (), ("+10%",)]) == []
    assert unique_marks([("10%",), ("100%",), ("10%",)]) == []


def test_scan_crop_keeps_the_pale_button_outline(tmp_path):
    pytest.importorskip("pypdfium2")
    image_module = pytest.importorskip("PIL.Image")
    from PIL import ImageDraw

    from app.modules.doc_ingest.parse.key_scan import scan_key_rows

    gray = image_module.new("RGB", (400, 300), "white")
    draw = ImageDraw.Draw(gray)
    for y in (30, 130, 230):
        draw.line((25, y, 375, y), fill="black", width=2)
    for x in (25, 135, 375):
        draw.line((x, 30, x, 230), fill="black", width=2)
    draw.rounded_rectangle((48, 55, 103, 105), radius=8, fill=(225, 225, 225), outline=(190, 190, 190), width=2)
    draw.rectangle((64, 72, 88, 88), fill="black")
    draw.rectangle((50, 165, 100, 200), fill="black")
    pdf = tmp_path / "key-table.pdf"
    gray.save(pdf, resolution=72)
    rows = scan_key_rows(pdf, 1)
    assert len(rows) == 2
    x0, y0, x1, y1 = rows[0][1][0]
    assert x0 <= 49 and x1 >= 102 and y0 <= 56 and y1 >= 104


def test_visual_trial_code_stays_outside_processing_signature():
    # `processing_signature` băm `parse/**`: code gói ảnh thử nằm trong đó sẽ buộc parse lại mọi run CRM.
    from app.modules.doc_ingest.sources.crm.process import MODULE, POST_BUILD_ONLY

    signed = [p for p in (MODULE / "parse").rglob("*.py")
              if p.relative_to(MODULE).as_posix() not in POST_BUILD_ONLY]
    sources = "".join(p.read_text(encoding="utf-8") for p in signed)
    assert "def read_crop_text" not in sources and "def scan_key_rows" not in sources


def test_visual_classification_uses_per_asset_caption():
    element = SimpleNamespace(normalized_type="picture", pdf_page_index=8, bbox=None, flags=[])
    chunk = SimpleNamespace(section_path=["DIMENSION"], assets=[1, 2, 3])
    assert _classify(element, chunk, "Front view of F54 controller", [])[1] == ("front",)
    assert _classify(element, chunk, "Back view of F54 controller", [])[1] == ("rear",)
    assert _classify(element, chunk, "", [])[0] == "unknown"
    element.flags = ["repeated_image"]
    assert _classify(element, chunk, "", [])[0] == "unknown"
    element.normalized_type = "watermark_candidate"
    assert _classify(element, chunk, "", [])[0] == "watermark"


def test_vietnamese_wiring_heading_and_scan_caption_are_recognized():
    element = SimpleNamespace(normalized_type="picture", pdf_page_index=8, bbox=None, flags=[])
    chunk = SimpleNamespace(section_path=["2.4 SƠ ĐỒ KẾT NỐI ĐẦU RA"], chunk_type="wiring", assets=[1])
    assert _classify(element, chunk, "", ["CN5"])[1:] == (("wiring",), "section_and_crop")
    assert _classify(element, chunk, "", [])[1:] == (("wiring",), "section_without_verified_labels")
    assert _classify(element, chunk, "Figure 1-3. Mt trưc ca b điu khin F10T", [])[1] == ("front",)
    chunk.assets = [1, 2]
    assert _classify(element, chunk, "", ["CN5"])[0] == "unknown"


def test_grid_recovery_preserves_icon_group_and_refuses_missing_description():
    element = SimpleNamespace(pdf_page_index=15, bbox=Box(x0=35, y0=36, x1=576, y1=180))
    objects = {15: {
        "paths": [{"x0": 216, "x1": 576, "y0": y, "y1": y + .5} for y in (36, 110, 179.5)],
        "bitmaps": [{"x0": x, "x1": x + 20, "y0": y, "y1": y + 20, "px_w": 95, "px_h": 95}
                    for x, y in [(42, 44), (80, 44), (42, 130)]],
    }}
    children = [SimpleNamespace(normalized_type="figure_text", text=text, bbox=Box(x0=230, y0=y, x1=420, y1=y+10))
                for text, y in [("Axis direction selection", 56), ("Another control", 140)]]
    recovered = _recover_grid(element, children, objects)
    assert [(description, len(icons)) for description, icons in recovered] == [
        ("Axis direction selection", 2), ("Another control", 1),
    ]
    assert _recover_grid(element, children[:1], objects) == []

