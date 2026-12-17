"""Narrow DEV shortcut for standalone axis-count questions. Never supply an answer here."""
import re
import unicodedata

from app.modules.chatbot.analysis.analyzer import AnalysisError, build_analysis
from app.modules.chatbot.extraction.validate_registry import guard_extracted_models
from app.modules.chatbot.schemas.system import Analysis, RunState
from app.modules.chatbot.schemas.system.analysis import Route
from app.modules.chatbot.schemas.system.security import SecurityAction


_AXIS_COUNT = re.compile(
    r"(?:(?:bộ điều khiển|model) )?(?P<model>f54|f86|f10t) "
    r"(?:(?:có|hỗ trợ|điều khiển)(?: được)? )?(?:bao nhiêu|mấy) trục(?: ạ)?[?.]?"
)


def _match(text: str) -> re.Match[str] | None:
    normalized = unicodedata.normalize("NFC", text).lower()
    return _AXIS_COUNT.fullmatch(" ".join(normalized.split()))


def axis_lookup(state: RunState, *, routing_version: str | None) -> Analysis | None:
    context = state.context
    if context is None or state.security is None or state.security.action != SecurityAction.ALLOW:
        return None
    conversation = context.conversation
    message = state.input.message
    if (conversation.state.pending or message.choice_ref or state.chosen_option
            or conversation.summary or context.query.origin != message.text
            or state.agent or state.evidence_models or state.request_context.widget_agent):
        return None
    match = _match(message.text)
    if not match:
        return None
    # Preserve context for mixed conversations, even if the last question looks simple.
    if any(m.role == "user" and not _match(m.content) for m in conversation.history):
        return None
    model = match["model"].upper()
    raw = {
        "standalone_query": message.text,
        "intent": "lookup.product_info",
        "product_models": [model],
        "spec_attributes": ["max_axis"],
        "model_dependency": "model_specific",
        "unresolved_mentions": [], "control_interface": [], "excluded_control_interface": [],
        "interface_match": "all", "unmapped_conditions": [],
        "handoff_reason": None, "history_conflict": False,
    }
    try:
        analysis = build_analysis(
            guard_extracted_models([raw], message.text),
            last_models=conversation.state.last_models,
            active_model=conversation.state.active_model,
            routing_version=routing_version,
        )
    except AnalysisError:
        return None
    query = analysis.sub_queries[0]
    if (query.route != Route.RETRIEVE or query.entities.product_models != [model]
            or query.entities.spec_attributes != ["max_axis"] or analysis.clarification):
        return None
    analysis.language = "vi"
    return analysis
