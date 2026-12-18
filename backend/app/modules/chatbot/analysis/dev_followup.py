"""Reconstruct only a closed, single-model substitution. Never reuse assistant facts."""
import re

from app.core.config import settings
from app.modules.chatbot.analysis.axis_lookup import axis_lookup
from app.modules.chatbot.analysis.dev_profile import dev_widget
from app.modules.chatbot.analysis.standalone_lookup import independent_crm_turn, standalone_lookup
from app.modules.chatbot.extraction.validate_registry import models_in_text
from app.modules.chatbot.schemas.system import Conversation


def parser_input(state, text):
    # Replace only the isolated parser input. Keep all security and channel checks.
    message = state.input.message.model_copy(update={"text": text})
    context = state.context.model_copy(update={
        "conversation": Conversation(),
        "query": state.context.query.model_copy(update={"origin": text}),
    })
    return state.model_copy(update={
        "input": state.input.model_copy(update={"message": message}), "context": context,
    })


def _recognize(state, text, *, routing_version=None):
    isolated = parser_input(state, text)
    if not independent_crm_turn(isolated):
        return None
    return axis_lookup(isolated, routing_version=routing_version) or standalone_lookup(
        isolated, routing_version=routing_version)


def review_question(state):
    if not (settings.crm_dev_followup_enabled and settings.crm_review_preserve_query_enabled
            and state.context and dev_widget(state) and state.analysis and not state.analysis.clarification
            and len(state.analysis.sub_queries) == 1):
        return None
    conv = state.context.conversation
    history = conv.history
    if (conv.summary or conv.state.pending or [m.role for m in history] != ["user", "assistant"]
            or not history[1].content.strip() or re.search(r"[?？…]", history[1].content)):
        return None
    text = " ".join(state.input.message.text.split())
    targets = models_in_text(text)
    if len(targets) != 1 or not re.fullmatch(
            r"(?:còn|vậy) " + re.escape(targets[0]) + r"(?: thì sao)?[?]?", text, re.I):
        return None
    original = history[0].content
    prior = _recognize(state, original)
    if not prior or len(prior.sub_queries) != 1:
        return None
    first = prior.sub_queries[0]
    old = first.entities.product_models
    if (len(old) != 1 or old == targets or conv.state.last_models != old or conv.state.active_model != old[0]
            or set(models_in_text(history[1].content)) - set(old)):
        return None
    question, count = re.subn(r"(?<!\w)" + re.escape(old[0]) + r"(?!\w)", targets[0], original, flags=re.I)
    candidate = _recognize(state, question)
    current = state.analysis.sub_queries[0]
    if (count != 1 or not candidate or len(candidate.sub_queries) != 1
            or current.intent != first.intent or current.entities.product_models != targets
            or current.entities != candidate.sub_queries[0].entities
            or current.retrieval_scope != candidate.sub_queries[0].retrieval_scope):
        return None
    # Recheck the model rewrite independently so a new condition cannot silently disappear.
    rewritten = _recognize(state, current.standalone_query)
    if not rewritten or rewritten != candidate:
        if not rewritten or rewritten.sub_queries[0].entities != current.entities or current.intent != "lookup.product_info":
            return None
        if current.entities.spec_attributes != ["max_axis"]:
            return None
    return question
