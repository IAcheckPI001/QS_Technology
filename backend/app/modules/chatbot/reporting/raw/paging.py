"""Kiểm tra quyền tiếp tục danh sách CRM. State lưu metadata, không lưu body hay hàng CRM."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime
from typing import TYPE_CHECKING

from app.modules.chatbot.schemas.system.facts import CrmPage
from app.modules.chatbot.schemas.system.raw_query import MAX_QUERY_OFFSET, RawOrder, RawQuery
from .compile import CompiledRaw, RawQueryError

if TYPE_CHECKING:
    from app.modules.chatbot.schemas.system import RunState

# Credential cũ chỉ có user_id: không dùng ID công khai làm khóa. Đổi worker thì yêu cầu mở lại.
_LOCAL_KEY = secrets.token_bytes(32)
_NEXT = re.compile(
    r"(?:(?:cho (?:tôi|mình|em|anh) |vui lòng |hãy )?(?:xem|hiển thị|liệt kê|cho xem|lấy|gửi|đọc)?\s*"
    r"tiếp(?: tục)?(?: (?:danh sách|trang|phần|các khách hàng|khách hàng))?(?: (?:vừa rồi|trên|trước|theo))?"
    r"|(?:trang|phần|danh sách) (?:kế|tiếp)(?: theo)?|xem thêm|xem tiep|tiep|next(?: page)?)(?: đi| nhé| giúp tôi)?[.!?]*",
    re.I,
)
_LIST = re.compile(r"\b(?:danh sách|liệt kê|ds|list|hiển thị|cho (?:tôi |mình )?xem)\b", re.I)
_SIZE = re.compile(r"\b(?:liệt kê|danh sách|xem|hiển thị|lấy|top|ds|list)\s+([1-9]\d{0,3})\b", re.I)
_OFFSET_REQUEST = re.compile(r"\b(offset|trang(?: số)?)\s+(\d{1,4})\b", re.I)


def continuing(text: str) -> bool:
    return bool(_NEXT.fullmatch(" ".join(text.split())))


def list_request(text: str) -> bool:
    """Chỉ dựng bảng tự động cho yêu cầu danh sách rõ ràng, không phải câu hỏi về một dòng."""
    return continuing(text) or bool(_LIST.search(text) and not re.search(
        r"\b(?:cuối cùng|đầu tiên là ai|thứ \d+|vì sao|tại sao|giải thích|phân tích|so sánh|khác nhau|"
        r"trong danh sách|danh sách (?:trước|trên|vừa rồi) (?:là|có))\b", text, re.I,
    ))


def requested_size(text: str) -> int | None:
    match = _SIZE.search(text)
    return int(match[1]) if match else None


def hide_key(text: str, prior: CrmPage | None) -> bool:
    if prior:
        return "id" not in prior.columns
    return not re.search(r"\b(?:id|uuid)\b", text, re.I) or bool(
        re.search(r"\b(?:ẩn|không (?:hiện|hiển thị|in|lấy)) (?:cột )?(?:id|uuid)\b", text, re.I)
    )


def contact_columns(text: str, query: RawQuery) -> RawQuery:
    """Phân biệt thông tin của khách với trường main_* khi model chọn sai biến thể."""
    if query.dataset != "customers" or continuing(text):
        return query
    columns = list(query.select)
    for field, pattern in (("phone", r"điện thoại(?! chính)"), ("email", r"email(?! chính)")):
        alias = f"main_{field}"
        if field not in columns and alias in columns and re.search(pattern, text, re.I):
            columns[columns.index(alias)] = field
    return query.model_copy(update={"select": columns})


def matches_subject(text: str, dataset: str | None = None) -> bool:
    """Câu yêu cầu danh sách khách, nhân viên hay phiếu hỗ trợ; có dataset thì kiểm dataset đúng
    đối tượng đó (bảng tra nhân viên để lọc danh sách khách không được xuất thành bảng)."""
    if continuing(text):
        return True
    subject = re.search(r"\b(?:liệt kê|danh sách|hiển thị|xem|ds)\s+(?:\d+\s+)?(?:các\s+)?(khách|nhân viên|phiếu hỗ trợ)\b",
                        text, re.I)
    if not subject:
        return False
    targets = {"khách": {"customers"}, "nhân viên": {"user_profiles", "user_roles", "auth_users"},
               "phiếu hỗ trợ": {"support_cases"}}
    return dataset is None or dataset in targets[subject[1].lower()]


def _sign(state: RunState, data: object) -> str:
    principal = state.principal
    token = principal.crm_access_token
    key = token.get_secret_value().encode() if token else _LOCAL_KEY
    payload = [state.input.session.session_id, state.request_context.channel.value,
               principal.tenant_id, principal.subject_id, principal.acting_user_id, data]
    return hmac.new(key, json.dumps(payload, sort_keys=True).encode(), hashlib.sha256).hexdigest()


def fingerprint(state: RunState, compiled: CompiledRaw) -> str:
    """Giữ thứ tự sort. Thứ tự cột, điều kiện AND và phần tử IN không đổi tập kết quả."""
    body = {k: v for k, v in compiled.body.items() if k not in ("offset", "limit", "filters", "select")}
    body["columns"] = sorted(compiled.columns)
    filters = []
    for item in compiled.body.get("filters", []):
        if item["op"] in ("in", "not_in") and isinstance(item.get("value"), list):
            item = dict(item, value=sorted(item["value"]))
        filters.append(json.dumps(item, sort_keys=True))
    body["filters"] = sorted(filters)
    return _sign(state, body)


def sign_page(state: RunState, page: CrmPage) -> str:
    return _sign(state, page.model_dump(mode="json", exclude={"signature"}))


def table_digest(state: RunState, answer: str) -> str:
    return _sign(state, ["table-v1", answer])


def previous(state: RunState, ttl: int) -> CrmPage | None:
    page = state.context.conversation.state.crm_page if state.context else None
    if not page or not hmac.compare_digest(page.signature, sign_page(state, page)):
        return None
    age = (state.request_context.received_at - page.started_at).total_seconds()
    return page if 0 <= age < ttl else None


def prepare(state: RunState, query: RawQuery, ttl: int) -> tuple[RawQuery, CrmPage | None]:
    """Chỉ áp offset đã cấp cho yêu cầu tiếp trang. Điều kiện mới bắt đầu từ 0."""
    text = state.input.message.text
    if continuing(text):
        page = previous(state, ttl)
        if page is None or page.status != "ready" or page.next_offset is None:
            raise RawQueryError("Không có trang tiếp theo an toàn. Hãy yêu cầu mở lại danh sách.")
        if query.dataset != page.dataset or query.mode != "list":
            raise RawQueryError("Xem tiếp phải dùng đúng bảng và chế độ list của danh sách vừa rồi.")
        limit = page.page_size
        if page.target is not None:
            limit = min(limit, page.target - page.next_offset)
        if limit < 1:
            raise RawQueryError("Đã hiển thị đủ số dòng yêu cầu.")
        # Tool công bố cả khóa phụ trong applied.order_by. Nếu LLM nhắc lại khóa đó,
        # để compiler tự thêm vào body, không biến khóa ẩn thành cột hiển thị.
        requested = [f"{o.field} {o.dir}" for o in query.order_by]
        if requested != page.order[:len(requested)]:
            raise RawQueryError("Không đổi thứ tự khi xem tiếp.")
        order = [RawOrder(field=k, dir=d) for k, d in (part.split() for part in page.order) if k in page.columns]
        return query.model_copy(update={
            "select": page.columns, "limit": limit, "offset": page.next_offset, "order_by": order,
        }), page
    if query.mode != "list":
        return query, None
    position = _OFFSET_REQUEST.search(text)
    if query.offset or position:
        if not position:
            raise RawQueryError("Không tự tính offset. Truy vấn mới bắt đầu ở offset 0.")
        index = int(position[2])
        expected = index if position[1].lower() == "offset" else (index - 1) * min(query.limit or 20, 50)
        if expected != query.offset:
            raise RawQueryError("Offset không khớp vị trí người dùng yêu cầu.")
    target = requested_size(text)
    if target and not query.offset and (query.limit or 20) > target:
        query = query.model_copy(update={"limit": target})
    return query, None


def make_page(state: RunState, *, dataset: str, columns: list[str], order: list[str],
              fingerprint: str, offset: int, count: int, total: int | None, more: bool,
              stable: bool, target: int | None, started: datetime, page_size: int) -> CrmPage:
    end = offset + count
    status = "ready"
    if not more or (target is not None and end >= target):
        status = "end"
    elif not stable:
        status = "unsafe_order"
    elif end > MAX_QUERY_OFFSET:
        status = "offset_limit"
    page = CrmPage(
        history_id=state.input.message.message_id, started_at=started, dataset=dataset, columns=columns,
        order=order, fingerprint=fingerprint, offset=offset, displayed_rows=count, total=total,
        target=target, page_size=page_size, next_offset=end if status == "ready" else None, status=status,
    )
    return page
