"""Dựng bảng từ bằng chứng riêng khi khách hỏi hai tính năng có dùng chung được không."""
import re

from app.modules.chatbot.retrieval.table_columns import DISPLAY_LABELS, DISPLAY_SPEC, model_rows, table_cells

_COMBINATION = re.compile(
    r"(?:(?:so sánh|đối chiếu) )?(?:bộ điều khiển )?([\w-]+) (?:với|và) ([\w-]+) "
    r"(?:về|có|có hỗ trợ|hỗ trợ|khác nhau thế nào về) ([a-z][a-z0-9-]{1,23}) "
    r"(?:khi (?:sử dụng|dùng|chạy)|kết hợp với) (ethercat|pulse train)(?: không)?",
    re.I,
)
_AVAILABILITY = {"✓": "Có", "✗": "Không hỗ trợ", "(option)": "Tùy chọn"}


def separate_capabilities(question: str, models: list[str], sources: dict[str, str]) -> str | None:
    """Chỉ dùng bảng đủ hai cột và hai hàng riêng. Nếu có bằng chứng chung, giữ câu do Agent soạn."""
    match = _COMBINATION.fullmatch(" ".join(question.split()).rstrip(" ?"))
    if not match or len(set(models)) != 2:
        return None
    first, second, name, interface = match.groups()
    order = [first.upper(), second.upper()]
    if set(order) != set(models):
        return None
    feature = name.casefold()
    if feature in {"khong", "not", "no", "without"}:
        return None
    interface = interface.casefold()
    rows = {}
    for sid, content in sources.items():
        if any(re.search(rf"\b{re.escape(feature)}\b", line.casefold()) and interface in line.casefold()
               for line in content.splitlines()):
            return None
        for header, row in model_rows(content, models):
            label, *values = table_cells(row)
            key = label.casefold()
            if key not in (feature, "control interface"):
                continue
            ordered = [values[header.index(model)] for model in order]
            if key in rows and rows[key][1] != ordered:
                return None
            rows[key] = (sid, ordered)
    if len(rows) != 2:
        return None
    sid, capabilities = rows[feature]
    other, interfaces = rows["control interface"]
    if not all(v.casefold() in _AVAILABILITY for v in capabilities):
        return None
    if not any(interface in v.casefold() for v in interfaces):
        return None
    if not all(re.fullmatch(r"(?:Pulse Train|EtherCAT) \((?:Standard|Optional)\)"
                            r"(?: · (?:Pulse Train|EtherCAT) \((?:Standard|Optional)\))*", v, re.I)
               for v in interfaces):
        return None
    feature_values = [f"{_AVAILABILITY[v.casefold()]} [{sid}]" for v in capabilities]
    interface_values = [f"{v} [{other}]" for v in interfaces]
    combination = [f"Không hỗ trợ {name.upper()} [{sid}]" if v == "✗" else "Chưa xác nhận"
                   for v in capabilities]
    return "\n".join([
        f"| Tiêu chí | {order[0]} | {order[1]} |", "|---|---|---|",
        f"| {name.upper()} | {' | '.join(feature_values)} |",
        f"| Giao tiếp | {' | '.join(interface_values)} |",
        f"| Dùng chung | {' | '.join(combination)} |",
        "", "Các thông số riêng chưa đủ để xác nhận khả năng dùng chung.",
    ])


def restore_display(answer: str, models: list[str], sources: dict[str, str], primary: str) -> str:
    """Chỉ hiển thị thuộc tính đã kiểm chứng nếu thấy đúng dòng phụ và hai cột trong bảng trả lời."""
    if len(sources) != 2 or primary not in sources or len(models) != 2:
        return answer
    sid, = sources.keys() - {primary}
    source = list(model_rows(sources[sid], models))
    if len(source) != 1:
        return answer
    header, row = source[0]
    key, *values = table_cells(row)
    if key.casefold() not in DISPLAY_LABELS or "(touch screen)" not in row.casefold():
        return answer
    targets = [(order, line) for order, line in model_rows(answer, models)
               if table_cells(line)[0].casefold() in DISPLAY_LABELS]
    if len(targets) != 1:
        return answer
    order, original = targets[0]
    rendered = []
    for model, cell in zip(order, table_cells(original)[1:]):
        value = values[header.index(model)]
        spec = DISPLAY_SPEC.fullmatch(value)
        if not spec or not re.match(rf"^{re.escape(spec[1])} inch(?:es)?\b", cell.replace(",", "."), re.I):
            return answer
        size = spec[1].replace(".", ",")
        qualifier = " cảm ứng" if spec[2] else ""
        rendered.append(f"{size} inch{qualifier} [{primary}][{sid}]")
    return answer.replace(original, f"| Màn hình | {' | '.join(rendered)} |", 1)
