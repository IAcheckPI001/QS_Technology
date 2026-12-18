
import json
import hashlib
import asyncio
import logging
from typing import Any

from app.core.tracing import current_span
from app.modules.chatbot.schemas.system import Analysis
from app.modules.chatbot.extraction.validate_registry import plan_turn, resolve_with_raw
from app.modules.chatbot.extraction.schema_builder import build_output_schema
from app.modules.chatbot.analysis.prompt import compact
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.analysis.prompt.prompt_builder import analysis_prompt_info, build_analysis_prompt

log = logging.getLogger(__name__)


class AnalysisError(RuntimeError):
    """Analysis could not produce a valid typed plan."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class QueryAnalyzer:
    def __init__(
        self,
        provider: OpenAIProvider,
        n_examples: int = 5,
        timeout_s: float = 8.0,
        prompt_version: str | None = None,
        intent_desc_version: str | None = None,
    ) -> None:
        self._provider = provider
        self._prompt = build_analysis_prompt(
            n_examples=n_examples, version=prompt_version, intent_desc_version=intent_desc_version)
        # Nhãn prompt (phiên bản khung, phiên bản mô tả intent, dấu nội dung) cho log và báo cáo eval.
        self.prompt_info = analysis_prompt_info(
            n_examples, version=prompt_version, intent_desc_version=intent_desc_version)
        self._timeout = timeout_s
        log.info("query_analysis prompt %s", self.prompt_info)

    def _coerce(self, resp: Any) -> dict | None:
        """Provider có thể trả dict, chuỗi JSON, hoặc chuỗi bị cắt do max_tokens."""
        if isinstance(resp, str):
            try:
                resp = json.loads(resp)
            except json.JSONDecodeError:
                return None
        if isinstance(resp, dict) and isinstance(resp.get("sub_queries"), list):
            return resp
        return None
    
    def request_parts(self, context_analysis: str) -> tuple[str, dict]:
        version = self.prompt_info["prompt_version"]
        prompt = compact.select_example(self._prompt, context_analysis) if version in compact.VERSIONS else self._prompt
        schema = compact.compact_schema() if version == "v4_compact" else build_output_schema()
        return prompt, schema

    async def analyze_raw(self, context_analysis: str, *, social_rules: str = "") -> dict:
        """Call the provider and return the validated raw LLM output."""
        current_span().set(
            prompt_version=self.prompt_info["prompt_version"],
            intent_desc_version=self.prompt_info["intent_desc_version"],
        )
        prompt, schema = self.request_parts(context_analysis)
        if social_rules:
            prompt += social_rules
            current_span().set(lab_social=True)
        if social_rules or self.prompt_info["prompt_version"] in compact.VERSIONS:
            current_span().set(analysis_prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest()[:12])
        RESPONSE_FORMAT = {
            "type": "json_schema",
            "json_schema": {"name": "query_analysis", "strict": True, "schema": schema},
        }
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": context_analysis},
        ]
        try:
            resp = await asyncio.wait_for(
                self._provider.chat_complete_json(messages=messages,
                                                  response_format=RESPONSE_FORMAT),
                timeout=self._timeout,
            )
        except asyncio.TimeoutError:
            log.warning("query_analysis timeout")
            raise AnalysisError("analysis_timeout", "Query analysis timed out.")
        except Exception as exc:
            log.exception("query_analysis provider error")
            raise AnalysisError("analysis_provider_error", "Query analysis failed.") from exc

        data = self._coerce(resp)
        if data is None:
            log.warning("query_analysis invalid output")
            raise AnalysisError("analysis_invalid_output", "Query analysis returned invalid output.")
        if self.prompt_info["prompt_version"] == "v4_compact":
            try:
                return compact.expand(data, context_analysis)
            except ValueError as exc:
                raise AnalysisError("analysis_invalid_output", "Invalid compact output.") from exc
        return data

    async def analyze(self, context_analysis: str) -> Analysis:
        data = await self.analyze_raw(context_analysis)
        return build_analysis(data["sub_queries"])


def build_analysis(
    raw_sub_queries: list[dict],
    *,
    pending_answer: str | None = None,
    resumed: bool = False,
    last_models: list[str] | tuple = (),
    active_model: str | None = None,
    routing_version: str | None = None,
) -> Analysis:
    """Resolve raw LLM sub-queries into a typed turn plan without calling the LLM.

    routing_version: phiên bản luật định tuyến (None = production, `registry.ROUTING_VERSION`).
    """
    if not raw_sub_queries:
        raise AnalysisError("analysis_invalid_output", "Query analysis returned no sub-query.")
    try:
        sub_queries, raws = resolve_with_raw(
            {"sub_queries": raw_sub_queries},
            last_models=last_models,
            active_model=active_model,
            routing_version=routing_version,
        )
        analysis = Analysis.from_plan(plan_turn(sub_queries))
    except (TypeError, ValueError, KeyError) as exc:
        log.warning("query_analysis plan validation failed")
        raise AnalysisError("analysis_invalid_plan", "Query analysis plan is invalid.") from exc
    analysis.raw_sub_queries = raws
    analysis.pending_answer = pending_answer
    analysis.resumed = resumed
    return analysis
