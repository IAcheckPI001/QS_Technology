import logging

from app.core.config import settings
from app.core.tracing import current_span
from app.modules.chatbot.analysis import service_lab
from app.modules.chatbot.analysis.dev_profile import hybrid_arm, use_c2
from app.modules.chatbot.analysis.standalone_lookup import check_technical_intent, standalone_lookup
from app.modules.chatbot.analysis.prompt.compact import VERSIONS
from app.modules.chatbot.retrieval.review_paraphrase import conditions_enabled
from app.modules.chatbot.analysis.axis_lookup import axis_lookup
from app.modules.chatbot.analysis.refine import clearly_vietnamese, refine_technical_lookup
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import RunState, RunContext
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.analysis.analyzer import AnalysisError, QueryAnalyzer, build_analysis
from app.modules.chatbot.analysis.prompt.registry_render import _j
from app.modules.chatbot.clarification import patch_pending
from app.modules.chatbot.extraction.validate_registry import guard_extracted_models

logger = logging.getLogger(__name__)


class AnalysisStage:
    name = "analysis_stage"

    def __init__(
        self,
        provider: OpenAIProvider,
        n_examples: int = 4,
        timeout_s: float = 8.0,
        prompt_version: str | None = None,
        intent_desc_version: str | None = None,
        routing_version: str | None = None,
        fast_path_channel: ChannelType | None = None,
    ) -> None:
        # prompt_version / intent_desc_version / routing_version = None: bản production; bản khác chỉ công cụ
        # eval truyền vào.
        self.analyzer = QueryAnalyzer(provider=provider, n_examples=n_examples, timeout_s=timeout_s,
                                      prompt_version=prompt_version,
                                      intent_desc_version=intent_desc_version)
        self._routing_version = routing_version
        self._refine = prompt_version == "v3"
        self._standard_prompt = prompt_version in (None, "v2", *VERSIONS) and intent_desc_version is None
        self._fast_path_channel = fast_path_channel
        self._compact = (
            QueryAnalyzer(provider=provider, n_examples=n_examples, timeout_s=timeout_s, prompt_version="v4_compact")
            if settings.crm_dev_c2_tester and prompt_version is None and intent_desc_version is None
            and routing_version is None else None
        )

    def build_context_analysis(self, context: RunContext) -> str:
        parts = []
        history = [
            {"role": item.role, "content": item.content}
            for item in context.conversation.history
        ]
        query = context.query.origin
        state = context.conversation.state
        if state and state.for_llm():
            parts.append(f"<state>{_j(state.for_llm())}</state>")
        if history:
            parts.append(f"<history>\n{history}\n</history>")
        if state and state.pending:
            pending = {
                "focus": state.pending.focus,
                "candidates": state.pending.candidates,
                "held_queries": [
                    sub_query.get("standalone_query")
                    for sub_query in state.pending.llm_raw.get("sub_queries") or []
                ],
            }
            parts.append(f"<pending>{_j(pending)}</pending>")
        parts.append(f"<query>{query}</query>")
        return "\n".join(parts)

    async def execute(self, state: RunState) -> RunState:
        if state.context is None:
            raise AnalysisError("analysis_context_missing", "Analysis requires a loaded context.")
        if state.analysis is not None:
            # Already resumed from a pending clarification without the LLM.
            current_span().set(analysis_mode="resumed")
            return state

        lab = (self._standard_prompt and (settings.crm_lab_social or settings.crm_lab_independent)
               and service_lab.eligible(state))
        social = lab and settings.crm_lab_social
        if social and (kind := service_lab.social_kind(state.input.message.text)):
            state.analysis = build_analysis([_acknowledgement(state.context.query.origin)],
                                            routing_version=self._routing_version)
            state.analysis.language = "vi"
            state.social_reply = kind
            current_span().set(analysis_mode="fast_path", rule_id="lab_" + kind, fallback=False)
            return state

        enabled = state.request_context.channel == self._fast_path_channel
        if enabled:
            analysis = axis_lookup(state, routing_version=self._routing_version)
            if analysis is not None:
                state.analysis = analysis
                current_span().set(analysis_mode="fast_path", rule_id="product_max_axis", fallback=False)
                return state
        if settings.crm_review_preserve_query_enabled and self._standard_prompt:
            analysis = standalone_lookup(state, routing_version=self._routing_version)
            if analysis is not None:
                state.analysis = analysis
                current_span().set(analysis_mode="fast_path", rule_id="crm_standalone", fallback=False)
                return state
        if lab and settings.crm_lab_independent and enabled:
            candidate = service_lab.independent_question(state, self._routing_version)
            if candidate:
                state.analysis = candidate
                current_span().set(analysis_mode="fast_path", rule_id="lab_independent", fallback=False)
                return state
        current_span().set(analysis_mode="llm", fallback=enabled)
        context = state.context
        last_models = context.conversation.state.last_models
        active_model = context.conversation.state.active_model
        analyzer = self.analyzer
        if self._compact and use_c2(state) and hybrid_arm(state) == "B3":
            analyzer = self._compact
        payload = self.build_context_analysis(context)
        options = {"social_rules": service_lab.SOCIAL_RULES} if social else {}
        try:
            data = await analyzer.analyze_raw(payload, **options)
        except AnalysisError as exc:
            if analyzer is not self._compact or exc.code != "analysis_invalid_output":
                raise
            current_span().set(compact_invalid=True)
            data = await self.analyzer.analyze_raw(payload, **options)
        # Bằng chứng là tin nhắn thật của người dùng, không phải context.query.origin:
        # khi agent gọi tra cứu, origin là câu agent tự viết và có thể chứa model
        # người dùng chưa từng nhắc. Ở luồng chat, hai giá trị này trùng nhau.
        # evidence_models: model tool agent đã xác nhận trong lượt (tìm theo bảng
        # capabilities, hoặc có trong nguồn agent trích); luồng chat luôn rỗng.
        evidence = "\n".join([
            state.input.message.text,
            *(message.content for message in context.conversation.history),
            *last_models,
            *state.evidence_models,
        ])
        raw_sub_queries = guard_extracted_models(list(data["sub_queries"]), evidence)
        pending = context.conversation.state.pending
        language = _language(data.get("language"))
        if self._standard_prompt and conditions_enabled() and not pending and language == "vi":
            checked = check_technical_intent(state, raw_sub_queries)
            if checked != raw_sub_queries:
                current_span().set(intent_corrected=True)
                raw_sub_queries = checked
        if (self._refine and not pending and not state.agent and not state.request_context.widget_agent
                and not state.evidence_models and state.input.message.text == context.query.origin):
            if language != "vi" and clearly_vietnamese(context.query.origin):
                language = "vi"
                current_span().set(language_corrected=True)
            refined = refine_technical_lookup(context.query.origin, raw_sub_queries)
            if refined != raw_sub_queries:
                current_span().set(intent_corrected=True)
            raw_sub_queries = refined
        answer = data.get("pending_answer") if pending else None
        if pending and answer:
            # Held sub-queries first so they survive the MAX_SUB_QUERIES cap.
            raw_sub_queries = [*patch_pending(pending, answer), *raw_sub_queries]
        elif pending and not raw_sub_queries and not pending.blocking:
            # "ok cảm ơn" after a general answer: an acknowledgement, not a choice.
            raw_sub_queries = [_acknowledgement(context.query.origin)]
        elif pending and not raw_sub_queries:
            # Reply to the clarification that answers nothing (e.g. "ok" with
            # several candidates): keep the held sub-queries and ask again.
            # resumed=True counts the attempt so the loop stops at the limit.
            held = list(pending.llm_raw.get("sub_queries") or [])
            if held:
                state.analysis = build_analysis(
                    held, resumed=True, last_models=last_models, active_model=active_model,
                    routing_version=self._routing_version,
                )
                state.analysis.language = language
                return state
        if not raw_sub_queries:
            # LLM không tách được ý nào và không còn ý đang chờ (nhận xét, "ok", "cảm ơn"…):
            # trả lời như chitchat thay vì báo analysis_invalid_output cho khách.
            logger.info("analysis returned no sub-query; treating as acknowledgement")
            raw_sub_queries = [_acknowledgement(context.query.origin)]
        state.analysis = build_analysis(
            raw_sub_queries,
            pending_answer=answer or None,
            resumed=bool(pending and answer),
            last_models=last_models,
            active_model=active_model,
            routing_version=self._routing_version,
        )
        state.analysis.language = language
        return state


def _language(value: object) -> str | None:
    """ISO 639-1 từ output LLM ("en", "EN", "en-US" -> "en"); giá trị lạ -> None."""
    if not isinstance(value, str):
        return None
    code = value.strip().lower().replace("_", "-").split("-", 1)[0]
    return code if len(code) == 2 and code.isascii() and code.isalpha() else None


def _acknowledgement(query: str) -> dict:
    """Chitchat sub-query for a reply that neither answers nor asks anything."""
    return {
        "standalone_query": query,
        "intent": "other.chitchat",
        "product_models": [],
        "unresolved_mentions": [],
        "control_interface": [],
        "excluded_control_interface": [],
        "interface_match": "all",
        "unmapped_conditions": [],
        "spec_attributes": [],
        "handoff_reason": None,
        "history_conflict": False,
        "model_dependency": "general",
    }
