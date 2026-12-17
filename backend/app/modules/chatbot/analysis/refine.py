"""Hai kiểm tra hẹp cho khung phân tích thử nghiệm v3, trước khi dựng kế hoạch."""
import re

from app.util.normalize import make_casefold_view

# Yêu cầu nhiều dấu hiệu độc lập. Không đoán từ mã máy, một từ, hay lời trích dẫn ngắn.
_VI_WORDS = frozenset({
    "máy", "bộ", "trục", "màn", "hình", "chạy", "bấm", "lỗi", "nó", "vẫn", "đang",
    "không", "còn", "có", "cách", "vậy", "được", "muốn", "nào", "là", "thì", "như",
    "cần", "đâu", "giúp", "gì", "với", "nhưng", "báo", "để", "chưa", "nhập", "mình", "của",
})
_QUOTED = re.compile(r'"[^"]*"|“[^”]*”|\x60[^\x60]*\x60')
_PARAMETER = re.compile(r"\b(?:tham số|thông số cài đặt|giới hạn mềm|thứ tự về gốc)\b")
_OPERATION = re.compile(r"\b(?:bù mòn dao|bù mòn dụng cụ|bù mòn theo trục|bù dao theo trục)\b")
_RULE = re.compile(r"\b(?:đơn vị|quy ước|tính theo|quy định|mục nào|tên mục|trang nào|giá trị mặc định)\b")


def clearly_vietnamese(message: str) -> bool:
    words = re.findall(r"[^\W\d_]+", _QUOTED.sub(" ", make_casefold_view(message)))
    matches = [word for word in words if word in _VI_WORDS]
    return len(set(matches)) >= 3 and len(matches) * 4 >= len(words)


def refine_technical_lookup(message: str, queries: list[dict]) -> list[dict]:
    """Chỉ sửa nhầm catalogue với quy ước vận hành cho một model đã xác định."""
    if len(queries) != 1:
        return queries
    item = queries[0]
    if (item.get("intent") != "lookup.product_info" or len(item.get("product_models") or []) != 1
            or item.get("unresolved_mentions") or item.get("history_conflict") or item.get("handoff_reason")):
        return queries
    text = make_casefold_view(message)
    if not _RULE.search(text):
        return queries
    if _OPERATION.search(text):
        intent = "guide.operation"
    elif _PARAMETER.search(text):
        intent = "guide.configuration"
    else:
        return queries
    return [dict(item, intent=intent, model_dependency="model_specific")]
