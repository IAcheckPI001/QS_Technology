"""Thử nghiệm P1. Chỉ xếp lại ứng viên đã qua bộ lọc quyền và ngưỡng của retriever."""
import re
import unicodedata

from app.modules.chatbot.retrieval.codes import extract_codes
from app.modules.chatbot.schemas.system import ChunkMatch


# Tên thường gặp trong câu hỏi tiếng Việt và tiêu đề/bảng thông số tiếng Anh.
# Một dòng là một tín hiệu xếp hạng, không xác nhận hai tính năng tương đương.
_TERMS = (
    ("kich thuoc", "dimension", "dimensions"),
    ("cam ung", "touch screen", "touchscreen", "touch panel"),
    ("man hinh", "screen", "monitor", "display"),
    ("ban phim", "keypad", "keyboard"),
    ("vong ho", "open loop"), ("vong kin", "closed loop", "close loop"),
    ("giao tiep", "control interface"), ("nguon cap", "cap nguon", "power supply", "power input"),
    ("he toa do", "coordinate system", "coordinate systems"),
    ("toa do", "coordinate", "coordinates"), ("toc do", "speed", "velocity"),
    ("so truc", "bao nhieu truc", "may truc", "axis control", "max axis", "axes"),
    ("truc chinh", "spindle"), ("tay quay", "mpg", "handwheel", "hand wheel"),
    ("ve goc", "ve home", "home", "homing", "zero return", "origin return"),
    ("cong tac", "switch"), ("dung khan", "emergency stop", "e stop"),
    ("ngo vao", "dau vao", "input signal", "inputs"), ("ngo ra", "dau ra", "output signal", "outputs"),
    ("chieu dai dao", "tool length"), ("bu dao", "tool compensation", "tool offset"),
    ("tuoi tho dao", "tool life"), ("do dao", "tool measurement", "tool setting"),
    ("mo phong", "simulation", "simulator", "simulate"), ("duong chay dao", "toolpath", "tool path"),
    ("lich su loi", "error log", "alarm history", "error history"),
    ("chep", "sao chep", "copy"), ("nap", "import"), ("bien tan", "inverter", "vfd"),
    ("gioi han mem", "soft limit", "software limit", "soft stroke"),
    ("ban kinh", "radius"), ("cung tron", "arc", "circular"),
    ("tham so", "parameter", "parameters"), ("thu tu", "sequence", "order"),
    ("chieu am", "negative"), ("doi chieu", "huong", "direction", "reverse"),
    ("truyen thong", "communication"), ("toc do xu ly", "block processing time"),
    ("phan hoi", "feedback"), ("sai so hanh trinh", "pitch error"),
    ("so sanh", "khac nhau", "selection table", "comparison", "general"),
    ("i o", "io"), ("mechatrolink",), ("ethercat",), ("rtcp",), ("tcp",),
    ("torque", "mo men"), ("look ahead",), ("analog",), ("usb",), ("plc",),
)
_WORDS = re.compile(r"[^a-z0-9]+")
# Không giữ văn bản của khách trong cache giữa các lượt.
_FOLD = {ord(char): None for char in unicodedata.normalize(
    "NFD", "àáảãạâăêôơư") if unicodedata.combining(char)}
_FOLD[ord("đ")] = "d"


def _view(text: str) -> str:
    folded = text.lower()
    if not folded.isascii():
        folded = unicodedata.normalize("NFD", folded).translate(_FOLD)
    return " " + _WORDS.sub(" ", folded).strip() + " "


def _terms(view: str) -> list[tuple[str, ...]]:
    return [terms for terms in _TERMS if _has(view, terms)
            and not (terms[0] == "so truc" and " truc chinh " in view)]


def _has(view: str, terms: tuple[str, ...]) -> bool:
    return any(f" {word} " in view for word in terms)


def compatible_subject(left: str, right: str) -> bool:
    """Hai câu gần vector vẫn có thể đổi đối tượng, giao tiếp hoặc chức năng."""
    return _terms(_view(left)) == _terms(_view(right))


def _section_terms(query: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Cụm nghiệp vụ → mục cần tra và dấu hiệu phụ, không suy ra thông số từ tên mục."""
    if _has(query, ("bu mon dao", "bu mon dung cu", "tool wear", "wear offset")):
        return ("offset", "tool compensation"), ("tool set", "tool wear", "wear offset")
    if _has(query, ("ve goc", "homing", "home sequence")) and _has(query, ("thu tu", "sequence", "order")):
        # Một số bảng OCR mất chữ m ở home/homing. Chỉ dùng khi tiêu đề là mục tham số.
        return ("parameter instructions", "homing parameters", "home sequence"), (
            "axis home", "axis homing", "axis ho e", "axis ho ing", "homing order")
    if _has(query, ("xung mm", "xung tren mm", "pulse mm", "pulses per mm")):
        return ("parameter instructions", "axis parameters"), ("pulse mm", "pulses per mm", "xung mm")
    if (_has(query, ("trang thai", "status", "monitor"))
            and _has(query, ("ngo vao", "ngo ra", "dau vao", "dau ra", "inputs", "outputs"))):
        return ("diagnostic", "diagnostics", "chan doan"), ("nc bit", "data bit", "data bits", "io monitor")
    return (), ()


def rerank(matches: list[ChunkMatch], question: str, models: list[str], *,
           section_rank: bool = False) -> list[ChunkMatch]:
    """Giữ nguyên điểm RRF để trace đối chiếu. Không cho văn bản bản duyệt tham gia tính điểm."""
    exact = [m for m in matches if m.verified_key and m.verified_exact]
    approved = exact or [m for m in matches if m.verified_key]
    documents = [m for m in matches if not m.verified_key]
    if len(approved) != 1:
        approved = []
    if len(documents) < 2:
        return approved + documents

    query = _view(question)
    sections, signals = _section_terms(query) if section_rank else ((), ())
    terms = _terms(query)
    codes = set(extract_codes(question, exclude=models))
    if not terms and not codes and not sections:
        return approved + documents

    def score(entry: tuple[int, ChunkMatch]) -> float:
        index, m = entry
        title = _view(m.section_title)
        body = _view(m.content)
        overlap = 0.0
        for group in terms:
            if group[0] == "giao tiep" and _has(body, ("pulse train", "ethercat", "mechatrolink")):
                overlap += 1.0
            elif group[0] == "so truc" and " multi axis control mode " in body:
                continue
            elif group[0] == "so sanh" and len(models) > 1:
                if all(_view(model) in body for model in models) and " selection table " in body:
                    overlap += 1.5 if " general " in body else 1.0
            elif _has(title, group) or _has(body, group):
                # Thiết bị lưu trữ là tín hiệu yếu nếu khách hỏi một thao tác cụ thể.
                weight = 0.4 if group[0] == "usb" and len(terms) > 1 else 1.0
                overlap += weight * (1.3 if _has(title, group) else 1.0)
        matched = len(codes.intersection(extract_codes(m.content + " " + m.section_title))) if codes else 0
        # Hạng đầu của hai nhánh RRF cộng lại xấp xỉ 0,033. Bảo toàn thứ tự hợp nhất
        # (gồm boost của target) làm điểm nền, ưu tiên mã cụ thể và cụm thuật ngữ.
        # Ưu tiên mục đúng chủ đề. Tín hiệu phụ trong một bảng khác không đủ để nâng hạng.
        bonus = 0.0
        if sections and _has(title, sections):
            bonus = 0.024 + (0.022 if _has(body, signals) else 0.0)
        return (bonus + 1 / (20 + index) + 0.035 * overlap / max(len(terms), 1)
                + 0.04 * matched / max(len(codes), 1) + 0.025 * m.vector_score)

    ranked = sorted(enumerate(documents), key=score, reverse=True)
    return approved + [m for _, m in ranked]


_COUNT = re.compile(
    r"(?im)^[ \t|*-]*(axis control|max\.? spindle(?: simultaneous control)?)[ \t:|=]+"
    r"(\d{1,3})[ \t]*\|?[ \t]*$"
)


def evidence_gaps(question: str, models: list[str], sources: list[dict]) -> list[str]:
    """Chỉ kiểm phần thực sự vào prompt. Không khẳng định bằng chứng đủ chỉ vì có từ khóa."""
    if not sources:
        return ["no_sources"]
    text = "\n".join(s["content"] for s in sources)
    gaps = []
    if set(extract_codes(question, exclude=models)) - set(extract_codes(text)):
        gaps.append("missing_code")
    view = _view(text)
    if any(not _has(view, group) for group in _terms(_view(question))
           if group[0] not in {"so sanh", "tham so", "doi chieu"}):
        gaps.append("missing_term")
    # Chỉ so cùng một nhãn và số đơn. Không so các cột của bảng nhiều model.
    if len(models) == 1:
        values: dict[str, set[int]] = {}
        for label, number in _COUNT.findall(text):
            values.setdefault(label.casefold().replace(".", ""), set()).add(int(number))
        if any(len(numbers) > 1 for numbers in values.values()):
            gaps.append("conflicting_counts")
    if all(s.get("verified") for s in sources):
        gaps.append("review_only")
    return gaps
