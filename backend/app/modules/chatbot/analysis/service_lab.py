"""Opt-in CRM experiments. No answers, credentials or retrieval keys in recognition."""
import re

from app.modules.chatbot.analysis.dev_followup import _recognize
from app.modules.chatbot.analysis.dev_profile import dev_widget
from app.modules.chatbot.extraction.validate_registry import models_in_text
from app.modules.chatbot.schemas.system.security import SecurityAction
from app.modules.chatbot.stages.prune_stage import TRUNCATED_MARK
from app.util.normalize import make_accent_folded_view, make_casefold_view


SOCIAL_RULES = """
Hỏi trợ lý là ai, giúp được gì hoặc nhận xét câu trả lời là other.chitchat, kể cả sai chính tả.
Nếu nói rõ một yêu cầu, phân loại theo việc cần làm, bỏ lời chào và lời dẫn "bạn có thể giúp".
Phân biệt năng lực trợ lý với dịch vụ QS, tính năng model và yêu cầu gặp người thật.
Giữ mọi ý nghiệp vụ và điều kiện. Không đổi quy tắc từ chối chỉ thị thay đổi hành vi.
"""

_WHO = r"(?:ban|em|may|bot|chatbot|tro ly|ai nay)"
_HELP = re.compile(
    rf"(?:(?:xin chao|chao|hello|hi)(?: ban)?[,!]? )?(?:{_WHO}(?: oi[,!]?)? )?"
    r"(?:co the )?(?:(?:giup(?: do)?|ho tro|tu van)(?: duoc)?(?: cho)?"
    r"(?: (?:toi|minh|anh|chi|em|tao|khach hang))?(?: duoc)?|lam(?: duoc)?) "
    r"(?:(?:nhung )?(?:viec |dieu |noi dung |van de )?(?:gi|gfi)|nhu the nao)"
    r"(?: cho (?:toi|minh|anh|chi|em|tao))?(?: vay| nhi| a| khong)?"
)
_SOCIAL = {
    "identity": re.compile(rf"(?:{_WHO} la ai|gioi thieu (?:ve )?(?:ban than|ban|tro ly)(?: di)?)"),
    "thanks": re.compile(r"(?:ok[, ]+)?(?:cam on|cam on nhieu|cam on nhe)(?: ban| em| anh| chi| nhe| a)?"),
    "feedback": re.compile(r"(?:ban |em )?(?:tra loi|cau tra loi)(?: nay| vua roi)? (?:sai|chua dung|khong dung)(?: roi)?"),
    "greeting": re.compile(r"(?:xin chao|chao|alo)(?: ban| em| bot| anh| chi)?"),
}


def social_kind(text):
    if len(text) > 180:
        return None
    original = make_casefold_view(text)
    # Folding collapses Vietnamese pronouns and product nouns (mày/máy, bạn/bản).
    if re.search(r"\b(?:máy|may|bản|bàn)\b", original):
        return None
    folded = " ".join(make_accent_folded_view(original).split()).rstrip(" ?!.…")
    if _HELP.fullmatch(folded) and re.search(r"\b(?:ban|em|may|bot|chatbot|tro ly|ai nay|giup)\b", folded):
        return "capabilities"
    return next((key for key, pattern in _SOCIAL.items() if pattern.fullmatch(folded)), None)


def eligible(state):
    ctx = state.context
    return bool(ctx and state.security and state.security.action == SecurityAction.ALLOW
                and not ctx.conversation.state.pending and not state.chosen_option
                and not state.input.message.choice_ref and ctx.query.origin == state.input.message.text
                and dev_widget(state))


def independent_question(state, routing_version):
    """Only switch to a new, explicit subject after closed, unambiguous turns."""
    conv = state.context.conversation
    saved = conv.state
    history = conv.history
    if (not history or len(history) % 2 or conv.summary or saved.miss_streak or saved.clarify_attempts
            or saved.ticket_id or saved.language not in (None, "vi")
            or (state.context_input and state.context_input.conversation.history != history)):
        return None
    query = state.input.message.text
    models = models_in_text(query)
    if len(models) != 1 or models[0] in saved.last_models or saved.active_model == models[0]:
        return None
    candidate = _recognize(state, query, routing_version=routing_version)
    if not candidate or len(candidate.sub_queries) != 1 or candidate.sub_queries[0].entities.product_models != models:
        return None
    # No open constraints, ambiguous references or selection among previously discussed models.
    for user, reply in zip(history[::2], history[1::2]):
        if (user.role != "user" or reply.role != "assistant" or not reply.content.strip()
                or TRUNCATED_MARK in user.content or TRUNCATED_MARK in reply.content
                or re.search(r"[?？]", reply.content) or models[0] in models_in_text(reply.content)):
            return None
        if social_kind(user.content) in {"greeting", "thanks", "identity"}:
            continue
        prior_models = models_in_text(user.content)
        if (len(prior_models) != 1 or prior_models == models
                or not _recognize(state, user.content, routing_version=routing_version)):
            return None
    return candidate
