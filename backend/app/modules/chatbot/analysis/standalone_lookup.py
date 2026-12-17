"""Phân tích câu CRM tự đủ thông tin, dùng lại mẫu tác vụ của đường đọc bản duyệt."""
import re

from app.modules.chatbot.analysis.analyzer import AnalysisError, build_analysis
from app.modules.chatbot.extraction.registry import REGISTRY
from app.modules.chatbot.extraction.validate_registry import guard_extracted_models, models_in_text
from app.modules.chatbot.retrieval import review_paraphrase
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import Analysis, Route, RunState
from app.modules.chatbot.schemas.system.security import SecurityAction
from app.util.normalize import make_casefold_view


# Không suy ra mã lỗi, loại giao tiếp hay thứ tự trục từ model.
_CATALOG = {
    "size": "dimension", "touch": "monitor_size", "rtcp": "rtcp",
    "bù dao": None, "quản lý tuổi thọ dao": None, "truyền thông": None,
    "xem trước chương trình": None, "power": None,
    "multitouch": "monitor_size", "gloves": None, "tool_time": None,
    "tool_count": None, "live_support": None,
}
_GUIDES = {
    "usb_import": "guide.operation", "simulate": "guide.operation",
    "speed_feedback": "guide.installation",
    "usb_export": "guide.operation", "live_simulation": "guide.operation",
    "speed_output": "guide.installation",
}


def independent_crm_turn(state: RunState) -> bool:
    context = state.context
    request = state.request_context
    if (not review_paraphrase.enabled() or not context or not state.security
            or state.security.action != SecurityAction.ALLOW
            or request.channel != ChannelType.CRM or not request.verified_tenant
            or request.widget_agent or state.agent or state.evidence_models):
        return False
    conversation = context.conversation
    message = state.input.message
    if (message.choice_ref or state.chosen_option or context.query.origin != message.text
            or conversation.summary or conversation.history or conversation.state.pending
            or conversation.state.active_model or conversation.state.last_models):
        return False
    return True


def technical_topic(question: str) -> str | None:
    """Gợi ý rà soát định tuyến. Không dùng để đổi kho của bản đã duyệt."""
    text = make_casefold_view(question)
    if ("bù mòn dao" in text and "đường kính" in text and "bán kính" in text
            and re.search(r"\b(?:quy định|tính theo|quy ước)\b", text)):
        return "guide.operation"
    if ("thứ tự về gốc" in text and "trục" in text
            and re.search(r"\b(?:trang|mục|tham số|cài đặt)\b", text)):
        return "guide.configuration"
    return None


def check_technical_intent(state: RunState, queries: list[dict]) -> list[dict]:
    if len(queries) != 1 or not independent_crm_turn(state):
        return queries
    item = queries[0]
    if (item.get("intent") != "lookup.product_info" or item.get("history_conflict")
            or item.get("handoff_reason") or item.get("unresolved_mentions")
            or item.get("unmapped_conditions") or item.get("control_interface")
            or item.get("excluded_control_interface")):
        return queries
    original = state.input.message.text
    rewritten = item.get("standalone_query") or ""
    topic = technical_topic(original)
    models = item.get("product_models") or []
    if (not topic or topic != technical_topic(rewritten) or len(models) != 1
            or models != models_in_text(original) or models != models_in_text(rewritten)
            or models[0] not in REGISTRY["coverage"]["technical_docs"]):
        return queries
    return [dict(item, intent=topic, model_dependency="model_specific")]


def standalone_lookup(state: RunState, *, routing_version: str | None) -> Analysis | None:
    if not independent_crm_turn(state):
        return None
    message = state.input.message

    models = models_in_text(message.text)
    subject = review_paraphrase.task(message.text, models)
    if not subject:
        return None
    if subject in _CATALOG:
        intent = "lookup.product_info"
    elif subject.startswith("wear:"):
        intent = "guide.operation"
    elif subject in _GUIDES:
        intent = _GUIDES[subject]
    else:
        return None
    query = review_paraphrase.normalize_request(message.text)
    if review_paraphrase.task(query, models) != subject:
        return None
    attr = _CATALOG.get(subject)
    raw = {
        "standalone_query": query, "intent": intent, "product_models": models,
        "spec_attributes": [attr] if attr else [], "model_dependency": "model_specific",
        "unresolved_mentions": [], "control_interface": [], "excluded_control_interface": [],
        "interface_match": "all", "unmapped_conditions": [],
        "handoff_reason": None, "history_conflict": False,
    }
    try:
        analysis = build_analysis(guard_extracted_models([raw], message.text), routing_version=routing_version)
    except AnalysisError:
        return None
    if analysis.clarification or len(analysis.sub_queries) != 1:
        return None
    sub = analysis.sub_queries[0]
    expected = "product_catalog" if subject in _CATALOG else "technical_docs"
    if (sub.route != Route.RETRIEVE or sub.intent != intent or sub.entities.product_models != models
            or not sub.retrieval_scope or sub.retrieval_scope.model_filter != models
            or sub.retrieval_scope.targets[0].domain != expected):
        return None
    analysis.language = "vi"
    return analysis
