"""Phạm vi câu so sánh catalog. Xác định nhóm khóa đã duyệt và ưu tiên tài liệu đủ điều kiện."""
import re
from dataclasses import dataclass

from app.core.config import settings
from app.util.normalize import normalize_nfc
from app.modules.chatbot.retrieval.evidence import _has, _terms, _view
from app.modules.chatbot.extraction.validate_registry import models_in_text
from app.modules.chatbot.schemas.system import ChunkMatch, RetrievalRequest

# Chỉ nhận câu tổng quan khi bỏ tên model và cụm hỏi chung không còn chủ đề khác.
# Tính năng lạ, số đo và điều kiện chưa hiểu giữ nguyên RRF.
_GENERAL = re.compile(
    r"\b(?:so sanh|doi chieu|khac biet|khac nhau|giong nhau|"
    r"uu nhuoc diem|lua chon|nen chon|tong quan|thong so chinh|thong so ky thuat|"
    r"bo dieu khien|phan van|canh nhau|compare|comparison|difference|"
    r"su|cac|cua|de|chon|phu hop|giua|voi|va|hay|hon|gi|nao|the|nhung|nhu|o|dau|diem|chinh|co|"
    r"may|model|dong|loai|hai|nay|tren|cho|xin|toi|minh|giup|anh|em|ban|"
    r"tu van|muon|biet|xem|dang|dat|la|a|di|nhe|qs|astro|vs|and|or)\b"
)

# Phải có dấu hiệu trong nội dung. 'Max. PLC Axis control' không phải số trục CNC.
_OVERVIEW = (
    ("axis control", "so truc"), ("dimension", "dimensions", "kich thuoc"),
    ("monitor", "man hinh"), ("i o", "io"), ("control interface", "pulse train", "ethercat"),
)
_EXTRA = (("atc", "thay dao tu dong"), ("dwo",), ("twp",), ("backlash", "bu ro"),
          ("quan ly dao", "tool manager", "tool management"), ("pulse train", "dieu khien xung"))


@dataclass(frozen=True)
class Focus:
    mode: str
    groups: tuple[tuple[str, ...], ...] = ()


def comparison_aliases_enabled() -> bool:
    return (settings.crm_review_evidence_lab and settings.retrieval_comparison_focus_enabled
            and settings.crm_review_comparison_exact_enabled and settings.crm_review_semantic_key_enabled)


def comparison_context_enabled() -> bool:
    return settings.crm_comparison_context_lab and comparison_aliases_enabled()


def comparison_aliases(question: str, models: list[str]) -> set[str]:
    """Chỉ đổi cách hỏi đối xứng. Phần tiêu chí phải trùng hoàn toàn, không bỏ từ lạ."""
    if len(models) != 2 or len(set(models)) != 2:
        return set()
    a, b = sorted(model.casefold() for model in models)
    pairs = [f"{left} {join} {right}" for left, right in ((a, b), (b, a)) for join in ("và", "với")]
    forms = (
        "so sánh {}", "so sánh bộ điều khiển {}", "so sánh hai model {}",
        "so sánh tổng quan {}", "đối chiếu hai model {}", "so sánh sự khác nhau giữa {}",
        "{} khác nhau thế nào", "{} có gì khác nhau",
    )
    titles = {template.format(pair) for template in forms for pair in pairs}
    text = " ".join(normalize_nfc(question).casefold().split()).rstrip(" ?")
    text = text.removesuffix(" giúp mình")
    if comparison_context_enabled():
        # Mẫu trọn câu, không biến câu chọn mua hay điều kiện thành so sánh chung.
        overview = titles | {
            f"{prefix} {pair}" for pair in pairs for prefix in (
                "so sánh những điểm khác biệt chính giữa", "điểm khác biệt giữa",
                "so sánh các thông số chính của", "khác biệt giữa",
            )
        } | {
            f"{left} hay {right}, {who} muốn biết điểm khác biệt chính"
            for left, right in ((a, b), (b, a)) for who in ("tôi", "mình")
        }
        if text in overview:
            return overview
    if text in titles:
        return titles
    # Chỉ một tên tính năng. Không gom thuật ngữ gần nghĩa, phép phủ định hoặc câu có điều kiện.
    for title in titles:
        if text.startswith(title + " về "):
            subject = text.removeprefix(title + " về ")
            break
    else:
        for pair in pairs:
            if text.startswith("so sánh sự khác nhau về ") and text.endswith(" giữa " + pair):
                subject = text.removeprefix("so sánh sự khác nhau về ").removesuffix(" giữa " + pair)
                break
        else:
            return set()
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,23}", subject):
        return set()
    return ({f"{t} về {subject}" for t in titles}
            | {f"so sánh sự khác nhau về {subject} giữa {p}" for p in pairs})


def equivalent_comparison(origin: str, query: str, models: list[str]) -> bool:
    if origin == query:
        return True
    if not comparison_aliases_enabled():
        return False
    aliases = comparison_aliases(origin, models)
    return bool(aliases) and aliases == comparison_aliases(query, models)


def exact_comparison(request: RetrievalRequest) -> bool:
    """Bản duyệt phải trùng câu chuẩn hóa và toàn bộ tập model. Chặn viết lại đổi điều kiện."""
    models = request.model_filter or []
    origin = request.comparison_origin
    if (not origin or len(set(models)) < 2 or request.domain != "product_catalog"
            or request.product_scope_mode != "comparison" or set(models_in_text(origin)) != set(models)):
        return False
    query = request.queries[0].query
    if equivalent_comparison(origin, query, models):
        return True
    # Chỉ cho đổi liên từ giữa hai mã đầy đủ, không thay từ ở phần điều kiện.
    codes = "|".join(re.escape(model) for model in models)
    joiner = re.compile(rf"\b({codes})\s+(?:với|và)\s+(?=(?:{codes})\b)", re.IGNORECASE)
    return joiner.sub(r"\1 và ", origin) == joiner.sub(r"\1 và ", query)


def comparison_focus(request: RetrievalRequest) -> Focus:
    if request.domain != "product_catalog" or request.product_scope_mode != "comparison":
        return Focus("original")
    query = request.queries[0].query
    views = [_view(t) for t in dict.fromkeys((request.comparison_origin or query, query))]
    groups = []
    for view in views:
        groups.extend(g for g in _terms(view) if g[0] not in {"so sanh", "doi chieu"})
        groups.extend(g for g in _EXTRA if _has(view, g))
    if groups:
        return Focus("focused", tuple(dict.fromkeys(groups)))
    if request.control_interface or request.spec_attributes or request.scopes:
        return Focus("original")
    for view in views:
        for model in request.model_filter or []:
            view = view.replace(_view(model), " ")
        if _GENERAL.sub("", view).strip():
            return Focus("original")
    return Focus("overview", _OVERVIEW)


def prioritize(items: list[ChunkMatch], focus: Focus) -> list[ChunkMatch]:
    """Ưu tiên phần còn thiếu trong từng nhóm riêng/chung. Đồng hạng giữ nguyên thứ tự."""
    if not focus.groups or len(items) < 2:
        return items
    coverage = {}
    for item in items:
        body = _view(item.content).replace(" plc axis control ", " ").replace(" multi axis control mode ", " ")
        coverage[item.id] = {i for i, terms in enumerate(focus.groups) if _has(body, terms)}
    missing = set(range(len(focus.groups)))
    rest = list(items)
    ranked = []
    while missing and rest:
        best = max(rest, key=lambda m: len(coverage[m.id] & missing))
        if not coverage[best.id] & missing:
            break
        ranked.append(best)
        rest.remove(best)
        missing -= coverage[best.id]
    return ranked + rest
