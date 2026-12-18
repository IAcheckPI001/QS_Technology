"""Cắt cột model không được hỏi khỏi bảng markdown trong chunk (câu so sánh).

Bảng chọn model của catalog có một cột cho mỗi model (F54 | F86 | F10T | ASTRO-10S). Khi so sánh
hai model, các cột thừa làm LLM gán nhầm cột (kiểm thật 2026-11-20: giá trị cột F54 bị ghi cho F86).
Cột được coi là cột model khi tiêu đề chỉ ra đúng một model của registry (mã hoặc alias, vd
"ASTRO-10S" → 10S); cột khác (tên thuộc tính, đơn vị) luôn giữ. Bảng không có cột nào của model
được hỏi thì giữ nguyên. Hàm thuần, áp được cho mọi tài liệu (không dựa vào tên tài liệu).
"""

import re
from collections.abc import Callable, Collection, Iterator

HeaderModels = Callable[[str], list[str]]


def table_cells(line: str) -> list[str]:
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [cell.strip() for cell in inner.split("|")]


def _column_model(cell: str, header_models: HeaderModels) -> str | None:
    models = header_models(cell)
    if len(models) == 1:
        return models[0]
    exact = [model for model in models if model.casefold() == cell.replace(" ", "").casefold()]
    return exact[0] if len(exact) == 1 else None


def _trim_table(lines: list[str], keep: Collection[str], header_models: HeaderModels) -> list[str]:
    header = table_cells(lines[0])
    models = [_column_model(cell, header_models) for cell in header]
    if not any(model in keep for model in models if model):
        return lines
    keep_index = [index for index, model in enumerate(models) if model is None or model in keep]
    if len(keep_index) == len(header):
        return lines
    trimmed = []
    for line in lines:
        cells = table_cells(line)
        if len(cells) != len(header):
            return lines                 # bảng lệch số cột: không đoán, giữ nguyên
        trimmed.append("| " + " | ".join(cells[index] for index in keep_index) + " |")
    return trimmed


def trim_model_columns(content: str, keep: Collection[str], header_models: HeaderModels) -> str:
    """Bỏ cột của model không thuộc `keep` trong mọi bảng markdown của `content`."""
    if "|" not in content or not keep:
        return content
    out: list[str] = []
    table: list[str] = []

    def flush() -> None:
        if len(table) >= 2:
            out.extend(_trim_table(table, keep, header_models))
        else:
            out.extend(table)
        table.clear()

    for line in content.split("\n"):
        if line.lstrip().startswith("|"):
            table.append(line)
            continue
        flush()
        out.append(line)
    flush()
    return "\n".join(out)


def model_rows(content: str, models: Collection[str]) -> Iterator[tuple[list[str], str]]:
    """Chỉ đọc bảng có đúng một cột cho mỗi model, không suy diễn từ vị trí cột."""
    header = []
    for line in content.splitlines():
        if not line.startswith("|"):
            header = []
            continue
        fields = table_cells(line)
        if not header:
            header = [value.upper() for value in fields[1:]]
            if len(header) != len(models) or set(header) != set(models):
                header = []
        elif len(fields) == len(header) + 1 and not re.fullmatch(r"[: -]+", fields[0]):
            yield header, line


DISPLAY_SPEC = re.compile(r"(\d+(?:\.\d+)?) inch(?:es)?( \(Touch screen\))?", re.I)
DISPLAY_LABELS = {"monitor", "display", "màn hình"}


def supplemental_display(content: str, models: list[str], reviewed: str, header_models: HeaderModels) -> str | None:
    """Bổ sung loại màn hình khi cả hai kích thước khớp và bản duyệt chưa nói về cảm ứng."""
    text = reviewed.casefold().replace(",", ".")
    if len(models) != 2 or re.search(r"cảm ứng|touch|không|chưa", text):
        return None
    trimmed = trim_model_columns(content, set(models), header_models)
    rows = [(header, line) for header, line in model_rows(trimmed, models)
            if table_cells(line)[0].casefold() in DISPLAY_LABELS]
    if len(rows) != 1 or "(touch screen)" not in rows[0][1].casefold():
        return None
    header, row = rows[0]
    parts = re.split(r"\b(" + "|".join(map(re.escape, models)) + r")\b", text, flags=re.I)
    for model, value in zip(header, table_cells(row)[1:]):
        size = DISPLAY_SPEC.fullmatch(value)
        sizes = [n for code, segment in zip(parts[1::2], parts[2::2]) if code.casefold() == model.casefold()
                 for n in re.findall(r"\b(\d+(?:\.\d+)?) inch(?:es)?\b", segment)]
        if not size or sizes != [size[1]]:
            return None
    return f"| Specification | {header[0]} | {header[1]} |\n| --- | --- | --- |\n{row}"


__all__ = ["DISPLAY_SPEC", "DISPLAY_LABELS", "trim_model_columns", "table_cells", "model_rows", "supplemental_display"]
