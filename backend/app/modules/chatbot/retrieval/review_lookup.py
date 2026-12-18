"""Định danh phụ của lượt duyệt. Không đổi câu gửi embedding, khóa chính hoặc nội dung trả lời."""
import hashlib
import re
from functools import lru_cache
from itertools import product
from typing import TYPE_CHECKING

from app.core.config import settings
from app.modules.chatbot.retrieval import review_paraphrase
from app.modules.chatbot.retrieval.comparison import comparison_aliases, comparison_aliases_enabled
from app.modules.chatbot.retrieval.conditions import question_conditions
from app.modules.chatbot.retrieval.evidence import compatible_subject
from app.util.json_text import to_json
from app.util.knowledge_key import knowledge_key
from app.util.normalize import make_accent_folded_view, normalize_nfc

if TYPE_CHECKING:
    from app.modules.chatbot.schemas.system import RunState


# Chỉ nhận các câu hoàn chỉnh đã định nghĩa. Không rút gọn câu chứa điều kiện.
@lru_cache(maxsize=3)
def _axis_phrases(model: str) -> frozenset[str]:
    forms = product(("", "model ", "bộ điều khiển "), ("", "có ", "hỗ trợ ", "điều khiển ",
                    "có được ", "hỗ trợ được ", "điều khiển được "), ("bao nhiêu", "mấy"), ("", " ạ"))
    return frozenset(f"{prefix}{model.lower()} {verb}{count} trục{suffix}"
                     for prefix, verb, count, suffix in forms) | {
        f"số trục tối đa của {model.lower()} là bao nhiêu",
        f"số trục của {model.lower()} là bao nhiêu",
    }


def _plain(text: str) -> str:
    return " ".join(normalize_nfc(text).lower().split()).rstrip(" ?")


def _axis_model(question: str, domain: str, models: list[str]) -> str | None:
    if domain != "product_catalog" or len(models) != 1 or models[0] not in {"F54", "F86", "F10T"}:
        return None
    return models[0] if _plain(question).removesuffix(".") in _axis_phrases(models[0]) else None


@lru_cache(maxsize=6)
def _legacy_axis_keys(model: str, internal: bool) -> tuple[str, ...]:
    return tuple(knowledge_key(phrase + end, "product_catalog", [model], internal)
                 for phrase in sorted(_axis_phrases(model)) for end in ("", "."))


def _axis_hash(model: str) -> str:
    return hashlib.sha256(f"axis-count-v1:{model}".encode()).hexdigest()


def candidate_keys(question: str, domain: str, models: list[str], internal: bool, lookup: str | None) -> list[str]:
    """Tra cả các khóa P1.1 chưa có ánh xạ. Hai bản khác nhau phải được coi là mơ hồ."""
    model = _axis_model(question, domain, models)
    if model and lookup == scoped_lookup(_axis_hash(model), domain, models, internal):
        return list(_legacy_axis_keys(model, internal))
    if domain == "product_catalog" and comparison_aliases_enabled():
        aliases = comparison_aliases(question, models)
        if aliases:
            return sorted(knowledge_key(q + suffix, domain, models, internal)
                          for q in aliases for suffix in ("", " giúp mình"))
    return [knowledge_key(question, domain, models, internal)]


def scoped_lookup(digest: str | None, domain: str, models: list[str], internal: bool) -> str | None:
    return knowledge_key(digest, domain, models, internal) if digest else None


# Độ gần vector và chuỗi từ phủ định không đủ để phân biệt chiều, thiết bị hay loại trục.
_PROTECTED = re.compile(
    r"\b(?:truc|axis|axes|spindles?|plc|noi suy|ethercat|interpolation|driver|usb|encoder|"
    r"ngo (?:vao|ra)|dau (?:vao|ra)|phan hoi|dieu toc|tin hieu|inputs?|outputs?|feedback)\b"
)


def can_match_near(question: str, other: str, *, strict: bool) -> bool:
    if strict and any(_PROTECTED.search(make_accent_folded_view(q)) for q in (question, other)):
        return False
    if strict and settings.retrieval_evidence_enabled and not compatible_subject(question, other):
        return False
    return question_conditions(question) == question_conditions(other)


def matches_review(question: str, other: str, *, models: list[str], similarity: float | None,
                   expand: bool) -> bool:
    """Kiểm cùng điều kiện ở đường đọc, chọn đích sửa và duyệt lại."""
    if review_paraphrase.enabled():
        left = review_paraphrase.task(question, models)
        right = review_paraphrase.task(other, models)
        if left or right:
            if left != right:
                return False
            if expand:
                return similarity is None or similarity >= review_paraphrase.CANDIDATE_FLOOR
        if similarity is not None and similarity < settings.crm_review_similarity:
            return False
    return can_match_near(
        question, other, strict=settings.crm_review_semantic_key_enabled)


def review_scope_changed(origin: str, rewritten: str, domain: str, models: list[str]) -> bool:
    if domain == "product_catalog" and len(models) == 2 and comparison_aliases_enabled():
        return comparison_aliases(origin, models) != comparison_aliases(rewritten, models)
    return _axis_model(origin, domain, models) != _axis_model(rewritten, domain, models)


def attribute_conflict(state: "RunState") -> bool:
    """Không tin khóa từ câu viết lại làm mất hoặc đổi đối tượng cần đếm."""
    if not state.analysis or len(state.analysis.sub_queries) != 1:
        return False
    sq = state.analysis.sub_queries[0]
    if not sq.retrieval_scope:
        return False
    origin = state.input.message.text
    models = sq.retrieval_scope.model_filter or []
    domain = sq.retrieval_scope.targets[0].domain
    if (review_scope_changed(origin, sq.standalone_query, domain, models)
            or review_paraphrase.changed_scope(origin, sq.standalone_query, models)):
        return True
    if not _axis_model(sq.standalone_query, domain, models):
        return False
    return (bool(set(sq.entities.spec_attributes) - {"max_axis"})
            or bool(sq.entities.control_interface or sq.entities.excluded_control_interface
                    or sq.entities.unmapped_conditions))


_IO_DIRECTION = re.compile(r"\b(?:ngõ|đầu)\s+(vào|ra)\b", re.IGNORECASE)


def _io_alias(origin: str, rewrite: str, attributes: list[str]) -> list[str] | None:
    """Chỉ biến thể nhãn I/O của cùng câu gốc. Không suy ra chiều từ một phía."""
    if attributes not in ([], ["io"]):
        return None
    source = _IO_DIRECTION.findall(origin.casefold())
    if len(source) != 1 or source != _IO_DIRECTION.findall(rewrite.casefold()):
        return None
    return [] if attributes else ["io"]


def lookup_hash(state: "RunState", *, io_alias: bool = False) -> str | None:
    """Chỉ lưu digest. Không dùng riêng câu gốc cho câu nối tiếp, so sánh hay nối làm rõ."""
    analysis, ctx = state.analysis, state.context
    if (not analysis or not ctx or len(analysis.sub_queries) != 1 or analysis.resumed
            or analysis.clarification or ctx.conversation.state.pending or state.agent
            or state.evidence_models or state.request_context.widget_agent or state.chosen_option
            or state.input.message.choice_ref or ctx.query.origin != state.input.message.text):
        return None
    sq = analysis.sub_queries[0]
    plan = sq.retrieval_scope
    if (not plan or plan.product_scope_mode == "comparison" or len(plan.model_filter or []) != 1
            or sq.entities.unresolved_mentions or sq.entities.unmapped_conditions or sq.unsupported_models):
        return None
    models = list(plan.model_filter)
    if models != sq.entities.product_models:
        return None
    origin = normalize_nfc(ctx.query.origin).strip()
    conversation = ctx.conversation
    attributes = sorted(sq.entities.spec_attributes)
    if io_alias:
        if sq.intent != "guide.operation" or plan.targets[0].domain != "technical_docs":
            return None
        alternate = _io_alias(origin, sq.standalone_query, attributes)
        if alternate is None:
            return None
        attributes = alternate
    model = _axis_model(origin, plan.targets[0].domain, models)
    if (model and _axis_model(sq.standalone_query, plan.targets[0].domain, models) == model
            and sq.intent == "lookup.product_info" and sq.entities.spec_attributes == ["max_axis"]
            and not sq.entities.control_interface and not sq.entities.excluded_control_interface
            and conversation.state.active_model in (None, model)
            and set(conversation.state.last_models or []).issubset({model})
            and not conversation.summary and all(
                _axis_model(m.content, plan.targets[0].domain, models) == model
                for m in conversation.history if m.role == "user")):
        return _axis_hash(model)
    identity = [
        "repeat-v1", origin, sq.intent, models, attributes,
        sorted(sq.entities.control_interface), sorted(sq.entities.excluded_control_interface),
        sq.entities.interface_match, conversation.summary, conversation.state.active_model,
        conversation.state.last_models, [(m.role, m.content) for m in conversation.history],
    ]
    return hashlib.sha256(to_json(identity).encode()).hexdigest()


def verified_axis_model(state: "RunState", question: str) -> str | None:
    """Chỉ nhận định danh đếm trục độc lập đã kiểm tra cả lịch sử trong lookup_hash."""
    if not state.review_lookup or state.review_blocked or not state.analysis or len(state.analysis.sub_queries) != 1:
        return None
    scope = state.analysis.sub_queries[0].retrieval_scope
    if not scope:
        return None
    model = _axis_model(question, scope.targets[0].domain, scope.model_filter or [])
    if model and state.review_lookup == _axis_hash(model) == lookup_hash(state):
        return model
    return None
