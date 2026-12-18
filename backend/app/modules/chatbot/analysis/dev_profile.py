"""Opt-in comparison for one non-agent CRM DEV tester, independent of access rights."""
import re

from app.core.config import settings
from app.modules.chatbot.analysis.standalone_lookup import independent_crm_turn
from app.modules.chatbot.extraction.validate_registry import models_in_text
from app.modules.chatbot.retrieval.review_paraphrase import conditions_enabled
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.security.principal import CRM_DEV_TENANT, WIDGET_INTEGRATION
from app.modules.chatbot.schemas.system import RunState
from app.util.normalize import make_casefold_view


def dev_widget(state: RunState) -> bool:
    ctx, user = state.request_context, state.principal
    return bool(
        user.acting_user_id
        and ctx.channel == ChannelType.CRM and ctx.origin == "live"
        and ctx.verified_tenant == user.tenant_id == CRM_DEV_TENANT
        and user.subject_id == WIDGET_INTEGRATION and user.authn_method == "service_key"
        and ctx.public_docs_only and not ctx.widget_agent and not state.agent and not state.evidence_models
        and conditions_enabled() and settings.retrieval_evidence_enabled
    )


def use_scope(state: RunState) -> bool:
    tester = settings.crm_dev_scope_tester
    return (settings.crm_dev_scope_enabled and dev_widget(state)
            and (not tester or state.principal.acting_user_id == tester))


def use_c2(state: RunState) -> bool:
    return bool(settings.crm_dev_c2_tester and dev_widget(state)
                and state.principal.acting_user_id == settings.crm_dev_c2_tester)


def hybrid_arm(state: RunState) -> str:
    """Post-pilot policy C. Select before analysis, without seeing the model output."""
    if not independent_crm_turn(state):
        return "A"
    text = state.input.message.text
    if len(models_in_text(text)) != 1:
        return "A"
    # Capability questions about an action can be mistaken for instructions.
    folded = make_casefold_view(text)
    if re.search(r"\b(?:xem|chạy|chép|copy|mở|xuất|nhập)\b", folded) and re.search(
        r"\b(?:không|được không|được chứ)\s*[?.!]*$", folded
    ):
        return "A"
    return "B3"
