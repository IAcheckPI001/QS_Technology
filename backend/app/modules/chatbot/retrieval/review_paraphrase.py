"""Mẫu diễn đạt cùng tác vụ cho thử nghiệm CRM. Không lưu câu hỏi vào cache."""
import re

from app.core.config import settings
from app.util.normalize import make_casefold_view

# Chỉ hạ sàn lấy ứng viên cho câu có cấu trúc. Vẫn phải khớp toàn bộ mẫu cả hai phía.
CANDIDATE_FLOOR = 0.70

# Không xóa số, điều kiện, từ phủ định hoặc đổi thứ tự hai vế. Mỗi mẫu phải khớp
# toàn bộ phần còn lại sau khi tách đúng một tên model và lời dẫn/lời cảm ơn.
_LEAD = re.compile(r"^(?:cho (?:mình|tôi|em) hỏi |xin hỏi |chỉ giúp |hướng dẫn (?:giúp )?)")
_END = re.compile(r" (?:với ạ|với|ạ|vậy|bạn|giúp mình)$")
_FEATURE = re.compile(
    r"(?:có )?(?:(?:hỗ trợ|chức năng|tính năng) )?"
    r"(rtcp|bù dao|quản lý tuổi thọ dao|truyền thông|xem trước chương trình)"
    r"(?: được)? không"
)
_HOW = r"(?:(?:cách|làm sao|làm thế nào để|các bước) )?"
_TASKS = {
    "size": r"(?:có )?kích thước(?: tổng thể)?(?: của)?(?: là)? bao nhiêu",
    "touch": r"(?:có màn hình cảm ứng|màn hình(?: của)? có(?: hỗ trợ)? cảm ứng) không",
    "power": r"(?:dùng )?điện áp (?:cấp nguồn|nguồn cấp|nguồn)(?: cho)?(?: là)? bao nhiêu(?: v)?",
    "usb_import": _HOW + r"(?:sao chép|chép|copy) (?:file|tệp|chương trình) từ usb (?:vào|sang) "
                  r"(?:bộ nhớ(?: máy)?|bộ điều khiển|máy)"
                  r"(?: để chương trình vẫn còn sau khi rút usb)?"
                  r"(?: giao diện máy đang hiển thị tiếng anh)?",
    "simulate": _HOW + r"xem mô phỏng (?:đường chạy (?:của )?)?(?:chương trình|dao)"
                r"(?: trên màn hình)?(?: mà)? (?:máy không chạy(?: thật)?|(?:không|chưa) (?:cho máy chạy thật|chạy máy thật))"
                r"(?: bằng cách nào)?",
    "speed_feedback": r"(?:tìm )?(?:thông tin về )?chân (?:báo đã|phản hồi) đạt tốc độ"
                      r"(?: gửi ngược về bộ điều khiển)? không (?:hỏi chân|phải đường ra) điều tốc",
}
_PATTERNS = {name: re.compile(expr) for name, expr in _TASKS.items()}
_WEAR = re.compile(
    r"(?:phần )?bù mòn dao (?:theo )?(?:trục )?([xyz]) (?:được )?tính (?:theo )?"
    r"(?:đường kính hay bán kính|bán kính hay đường kính)"
    r"(?: và quy định này nằm ở đâu)?"
)


_SUPPORT = re.compile(r"\b(?:có )?(?:dùng|sử dụng) được (?:chức năng )?", re.IGNORECASE)
_VOLTAGE = re.compile(r"\bsử dụng điện áp ", re.IGNORECASE)
_SPEED_INPUT = re.compile(
    r"(?:chân|ngõ)(?: nào)? nhận (?:tín hiệu )?báo (?:đã )?đạt tốc độ từ biến tần "
    r"không phải (?:ngõ|đường) ra (?:đặt tốc độ|điều tốc)"
)

# Các điều kiện cần bằng chứng riêng. Không dùng ngưỡng mở rộng cho các nhóm này.
_CONDITIONS = {
    "live_simulation": _HOW + r"vừa (?:chạy máy thật|gia công) vừa xem mô phỏng(?: chương trình| đường chạy dao)?",
    "live_support": r"đang (?:chạy gia công|gia công|chạy máy thật) có (?:thể )?xem (?:được )?mô phỏng (?:đồng thời|cùng lúc) không",
    "speed_output": r"(?:(?:cần|tìm) )?(?:chân|ngõ ra) (?:đặt tốc độ|điều tốc)(?: cho biến tần)? "
                    r"không (?:hỏi|phải) (?:ngõ vào báo|chân phản hồi) (?:đã )?đạt tốc độ",
    "multitouch": r"(?:màn hình )?có (?:hỗ trợ )?cảm ứng đa điểm không",
    "gloves": r"(?:màn hình )?có (?:hỗ trợ )?cảm ứng khi đeo găng tay không",
    "tool_time": r"có (?:(?:hỗ trợ|chức năng|tính năng) )?quản lý tuổi thọ dao theo thời gian không",
    "tool_count": r"có (?:(?:hỗ trợ|chức năng|tính năng) )?quản lý tuổi thọ dao theo số lần gia công không",
}
_CONDITIONAL = {key: re.compile(expr) for key, expr in _CONDITIONS.items()}


def conditions_enabled() -> bool:
    return settings.crm_review_conditions_enabled and settings.crm_review_preserve_query_enabled and enabled()


def _qualified(text: str, model: str) -> str | None:
    # Ràng buộc vị trí của model ở vế nguồn trước khi tách tên máy.
    if re.fullmatch(_HOW + rf"(?:sao chép|chép|copy) (?:file|tệp|chương trình) từ "
                    rf"(?:bộ nhớ (?:máy )?|bộ điều khiển )?{model} (?:sang|ra|vào) usb", text):
        return "usb_export"
    if re.fullmatch(rf"kích thước(?: tổng thể)? của bộ điều khiển {model} (?:là )?bao nhiêu", text):
        return "size"
    subject = re.fullmatch(rf"(?:(?:trên |bộ điều khiển )?{model}[ ,]+(.+)|màn hình {model} (.+))", text)
    if not subject:
        return None
    body = (subject[1] or "màn hình " + subject[2]).replace(",", " ")
    body = " ".join(body.split())
    return next((name for name, pattern in _CONDITIONAL.items() if pattern.fullmatch(body)), None)


def normalize_request(question: str) -> str:
    """Chỉ dùng khi đã kiểm cả câu. Giữ tên model, chiều tín hiệu và trục."""
    text = " ".join(question.split())
    return _VOLTAGE.sub("dùng điện áp ", _SUPPORT.sub("có hỗ trợ ", text))


def task(question: str, models: list[str]) -> str | None:
    """Đối chiếu tiếng Việt có dấu. Không gom câu nhiều model hay yêu cầu bổ sung."""
    if len(models) != 1 or not models[0] or len(question) > 400:
        return None
    preserve = settings.crm_review_preserve_query_enabled and enabled()
    if preserve:
        question = normalize_request(question)
    text = " ".join(make_casefold_view(question).split()).rstrip(" ?.!")
    text = _END.sub("", _LEAD.sub("", text))
    model = re.escape(make_casefold_view(models[0]))
    if conditions_enabled():
        qualified = _qualified(text, model)
        if qualified:
            return qualified
    text, count = re.subn(rf"(?<!\S)(?:trên |^bộ điều khiển |^bộ |model )?{model}(?=[ ,;]|$)", " ", text)
    if count != 1:
        return None
    text = " ".join(re.sub("[,;]", " ", text).split())
    if preserve and _SPEED_INPUT.fullmatch(text):
        return "speed_feedback"
    feature = _FEATURE.fullmatch(text)
    if feature:
        return feature[1]
    wear = _WEAR.fullmatch(text)
    if wear:
        return "wear:" + wear[1]
    return next((key for key, pattern in _PATTERNS.items() if pattern.fullmatch(text)), None)


def enabled() -> bool:
    return settings.crm_review_semantic_key_enabled and settings.crm_review_paraphrase_enabled


def changed_scope(origin: str, rewritten: str, models: list[str]) -> bool:
    """Chặn cả khóa chính nếu câu viết lại biến một yêu cầu có điều kiện thành câu hỏi tính năng."""
    if not enabled() or origin == rewritten:
        return False
    before, after = task(origin, models), task(rewritten, models)
    if before == after:
        return False
    if before in _CONDITIONAL or before == "usb_export":
        return True
    # Các tác vụ dài thường có bổ ngữ ngoài mẫu. Chỉ chặn nếu xác định cả hai
    # nhưng khác nhau, hoặc phát hiện đảo chiều truyền tệp.
    if before and after:
        return True
    if after == "usb_import":
        return bool(re.search(r"\b(?:vào|sang|ra|tới) (?:ổ )?usb\b", make_casefold_view(origin)))
    return bool(after and not after.startswith("wear:")
                and after not in {"simulate", "speed_feedback"})


def allow_expansion(origin: str, rewritten: str, models: list[str]) -> bool:
    if not enabled():
        return False
    original = task(origin, models)
    if original in _CONDITIONAL or original == "usb_export":
        return False
    return original is not None and task(rewritten, models) == original
