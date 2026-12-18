"""Bảng CRM dựng từ phần output đã gửi, không phân tích lại Markdown do model sinh."""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from app.modules.chatbot.reporting.raw.compile import MAX_TEXT_CHARS
from . import paging
from .links import MAX_LINKS

if TYPE_CHECKING:
    from app.modules.chatbot.schemas.system import RunState
    from app.modules.chatbot.schemas.system.facts import CrmPage
    from app.modules.chatbot.tools.crm_query import QueryOutput

_LABELS = {
    "code": "Mã", "full_name": "Họ tên", "phone": "Điện thoại", "email": "Email", "source": "Nguồn",
    "company_name": "Công ty", "assigned_sales_id.username": "Phụ trách", "website": "Website",
    "created_at": "Ngày tạo", "updated_at": "Cập nhật", "assigned_at": "Ngày gán",
    "customer_type": "Loại khách", "status": "Trạng thái", "main_phone": "Điện thoại chính",
}
_ESCAPE = re.compile(r"([\\|`*~\[\]<>])|(?<=\w)_(?=\W)|(?<!\w)_")
_CONTACT = re.compile(r"(?:^|[._])(code|id|email|phone|username|url|website)$")


def cell(value: object, field: str) -> str:
    if value is None or value == "":
        return "—"
    text = str(value)
    if _CONTACT.search(field) and len(text) == MAX_TEXT_CHARS and text.endswith("…"):
        return "(giá trị bị cắt)"
    # Chặn bảng lồng, HTML, link tùy ý và trích dẫn [S1] trong dữ liệu.
    text = " ".join(text.splitlines()).replace("&", "&amp;")
    return _ESCAPE.sub(lambda m: "\\" + m[0], text)


_LINK_COLUMNS = ("code", "full_name", "name", "title")


def render(
    output: QueryOutput, page: CrmPage, *, can_continue: bool,
    link: Callable[[dict[str, Any]], str | None] | None = None,
) -> str:
    """`link(row)`: đường dẫn CRM của dòng (links.route) hoặc None. Có thì ô nhãn (mã/tên/tiêu đề, không có thì
    STT) thành link; tối đa links.MAX_LINKS dòng. Cột vẫn như cũ nên `recall` đọc được bảng."""
    start, end = page.offset + 1, page.offset + page.displayed_rows
    scope = f" trong {page.target} dòng yêu cầu" if page.target else ""
    lines = [f"**Dòng {start}–{end}**{scope}."]
    if page.total is not None:
        lines.append(f"CRM có {page.total} bản ghi phù hợp.")
    columns = page.columns
    lines.extend(["", "| STT | " + " | ".join(cell(_LABELS.get(k, k), k) for k in columns) + " |",
                  "| ---: |" + " --- |" * len(columns)])
    label = next((k for k in _LINK_COLUMNS if k in columns), None)
    linked = 0
    for n, row in enumerate(output.rows[:page.displayed_rows], start):
        cells = {k: cell(row.get(k), k) for k in columns}
        number = str(n)
        path = link(row) if link is not None and linked < MAX_LINKS else None
        if path:
            linked += 1
            if label is not None and cells[label] not in ("—", "(giá trị bị cắt)"):
                cells[label] = f"[{cells[label]}]({path})"
            else:
                number = f"[{n}]({path})"
        lines.append(f"| {number} | " + " | ".join(cells[k] for k in columns) + " |")
    lines.append("")
    source = [f"Nguồn: `{page.dataset}`"]
    if output.applied.date_range:
        period = output.applied.date_range
        source.append(f"`{period.field}` {period.from_date} – {period.to_date}")
    if output.applied.filters:
        # Không đưa lại giá trị filter (có thể là PII) vào cuối bảng.
        source.append("lọc " + ", ".join(f"`{' '.join(f.split()[:2])}`" for f in output.applied.filters))
    order = [o for o in page.order if o.split()[0] in columns]
    if order:
        source.append("sắp xếp " + ", ".join(f"`{o}`" for o in order))
    lines.extend([" · ".join(source) + ".", ""])
    if page.status == "end":
        lines.append("Đã hiển thị đủ số dòng yêu cầu." if page.target and end >= page.target
                     else "Đã hết danh sách.")
    elif page.status == "ready" and can_continue:
        bound = min(n for n in (page.target, page.total) if n is not None) if (
            page.target or page.total is not None
        ) else None
        left = f"Còn {bound - end} dòng. " if bound is not None else "Có thể còn dữ liệu. "
        lines.append(left + 'Nhắn “xem tiếp” để lấy trang sau.')
    else:
        lines.append("Mới hiển thị một phần. Hãy giảm số cột hoặc thu hẹp bộ lọc để phân trang an toàn.")
    return "\n".join(lines)


_ROW_QUESTION = re.compile(
    r"(?:người|khách(?: hàng)?|dòng) (đầu tiên|cuối cùng|đầu|cuối|thứ \d{1,3}) "
    r"(?:trong |của )?danh sách(?: trước| trên| vừa rồi)?(?: là ai)?"
    r"(?:[, ]+(?:(?:mã|số điện thoại|email|họ tên)(?: và |, )?)+(?: là gì)?)?[.?]*", re.I,
)


def position(text: str) -> int | None:
    match = _ROW_QUESTION.fullmatch(" ".join(text.split()))
    if not match:
        return None
    part = match[1].lower()
    if part.startswith("thứ"):
        return int(part.split()[1])
    return -1 if part.startswith("cuối") else 1


def recall(state: RunState, page: CrmPage, text: str) -> str:
    """Chỉ trích ô từ chính bảng backend đã ký. Không đọc bảng tự do hoặc đoạn history bị cắt."""
    missing = "Không còn đủ dữ liệu của bảng đã hiển thị. Vui lòng mở lại danh sách."
    if not state.context:
        return missing
    answer = next((m.content for m in state.context.conversation.history
                   if m.role == "assistant" and m.message_id == f"{page.history_id}:assistant"), "")
    if not answer or paging.table_digest(state, answer) != page.table_digest:
        return missing
    rows = [line for line in answer.splitlines() if line.startswith("| ")][2:]
    index = position(text)
    if not index or len(rows) != page.displayed_rows or index > len(rows):
        return missing
    # cell() escape mọi dấu | trong dữ liệu, nên chuỗi phân tách chỉ xuất hiện giữa hai ô.
    values = rows[index-1 if index > 0 else -1][2:-2].split(" | ")
    if len(values) != len(page.columns) + 1:
        return missing
    fields = dict(zip(page.columns, values[1:]))
    wanted = ["code", "full_name", "name", "title"]
    if "điện thoại" in text.lower():
        wanted.append("phone")
    if "email" in text.lower():
        wanted.append("email")
    parts = [f"{_LABELS.get(k, k)}: {fields[k]}" for k in wanted if k in fields]
    if not parts:
        return missing
    if any(k in wanted and k not in fields for k in ("phone", "email")):
        parts.append("Bảng trước không có đủ cột liên hệ được hỏi.")
    return f"Theo bảng vừa hiển thị, dòng {values[0]}:\n\n" + "  \n".join(parts)
