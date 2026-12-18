"""Task handlers for each route.

Handlers only turn analysis data into a structured task result; they never
call the LLM. The final wording is produced once per turn by AnswerComposer.
RETRIEVE is handled only when a Retriever is injected; without one the
scheduler marks it `handler_not_configured`.
"""

import logging
from collections.abc import Sequence

from app.core.config import settings
from app.core.tracing import span
from app.modules.chatbot.retrieval import Retriever
from app.modules.chatbot.retrieval.catalog_listing import CATALOG_LISTING, is_catalog_listing
from app.modules.chatbot.retrieval.audience import DEFAULT_AUDIENCES
from app.modules.chatbot.schemas.system import (
    Analysis,
    ExecutionTask,
    NormalizedTaskResult,
    RetrievalQuery,
    RetrievalRequest,
    RetrievalResult,
    RetrievalTarget,
    SubQueryAnalysis,
    TaskError,
    TaskKind,
    TaskStatus,
)

from .scheduler import TaskHandler

logger = logging.getLogger(__name__)


def _target(models: Sequence[str]) -> str | None:
    """Model của lần tra cứu cho dòng hoạt động ("F54"); nhiều model ghép bằng "/"."""
    names = [str(model) for model in models if model][:3]
    return "/".join(names) if names else None


def build_retrieval_requests(
    task_id: str,
    sub_query: SubQueryAnalysis,
    audiences: Sequence[str] = DEFAULT_AUDIENCES,
) -> tuple[list[RetrievalRequest], list[RetrievalRequest]]:
    """Map a sub-query's retrieval plan to (targets, fallback targets) requests.

    `audiences`: đối tượng xem được phép theo kênh; mặc định hẹp nhất (chỉ `public`)."""
    plan = sub_query.retrieval_scope
    if plan is None:
        raise ValueError(f"sub-query {sub_query.id} has no retrieval scope")
    query = RetrievalQuery(
        sub_query_id=sub_query.id,
        query=sub_query.standalone_query,
        answer_mode=plan.answer_mode,
    )

    listing = settings.retrieval_catalog_listing_enabled and is_catalog_listing(sub_query)

    def request(target: RetrievalTarget) -> RetrievalRequest:
        return RetrievalRequest(
            task_id=task_id,
            domain=target.domain,
            scopes=target.scopes,
            model_filter=plan.model_filter,
            product_scope_mode=(CATALOG_LISTING if listing and target.domain == "product_catalog"
                                else plan.product_scope_mode),
            control_interface=sub_query.entities.control_interface,
            spec_attributes=sub_query.entities.spec_attributes,
            queries=[query],
            boost=target.boost,
            audiences=list(audiences),
        )

    return (
        [request(target) for target in plan.targets],
        [request(target) for target in plan.fallback_targets],
    )


def build_task_handlers(
    analysis: Analysis,
    retriever: Retriever | None = None,
    audiences: Sequence[str] = DEFAULT_AUDIENCES,
    *,
    verified_tenant: str | None = None,
    comparison_origin: str | None = None,
    review_lookup: str | None = None,
    review_io_alias: str | None = None,
    review_question: str | None = None,
    review_expand: bool = False,
) -> dict[str, TaskHandler]:
    sub_queries = {sub_query.id: sub_query for sub_query in analysis.sub_queries}

    def sub_query_for(task: ExecutionTask) -> SubQueryAnalysis:
        return sub_queries[task.sub_query_ids[0]]

    def completed(
        task: ExecutionTask,
        status: TaskStatus = TaskStatus.COMPLETED,
        **metadata: str,
    ) -> NormalizedTaskResult:
        return NormalizedTaskResult(
            task_id=task.task_id,
            status=status,
            content=sub_query_for(task).standalone_query,
            metadata={"kind": task.kind.value, **metadata},
        )

    async def handle_direct(task: ExecutionTask) -> NormalizedTaskResult:
        return completed(task)

    async def handle_no_docs(task: ExecutionTask) -> NormalizedTaskResult:
        sub_query = sub_query_for(task)
        models = sub_query.unsupported_models or sub_query.entities.product_models
        # Span cho dòng hoạt động (event `status`): tra cứu không có tài liệu cho model này.
        with span("task.retrieve", "internal", task_id=task.task_id, target=_target(models), no_docs=True, hits=0):
            pass
        return completed(task, unsupported_models=",".join(models))

    async def handle_handoff(task: ExecutionTask) -> NormalizedTaskResult:
        reason = sub_query_for(task).handoff_reason or "human_request"
        return completed(task, TaskStatus.HANDED_OFF, handoff_reason=reason)

    async def handle_retrieve(task: ExecutionTask) -> NormalizedTaskResult:
        assert retriever is not None
        sub_query = sub_query_for(task)
        try:
            # Span mỗi lần tra cứu (WU-17 đợt 3A): chỉ số đếm, mã tài liệu, độ giống; không có câu hỏi hay nội dung.
            with span("task.retrieve", "internal", task_id=task.task_id,
                      target=_target(sub_query.entities.product_models)) as retrieve_span:
                targets, fallback_targets = build_retrieval_requests(task.task_id, sub_query, audiences)
                if settings.retrieval_comparison_focus_enabled and len(analysis.sub_queries) == 1:
                    for target in targets:
                        if target.product_scope_mode == "comparison" and target.domain == "product_catalog":
                            target.comparison_origin = comparison_origin
                            if (settings.crm_review_comparison_exact_enabled and settings.crm_review_semantic_key_enabled
                                    and len(targets) == 1 and not analysis.resumed and not analysis.clarification
                                    and not sub_query.entities.unresolved_mentions and not sub_query.unsupported_models
                                    and not sub_query.entities.unmapped_conditions and len(target.model_filter or []) > 1
                                    and comparison_origin):
                                target.verified_tenant = verified_tenant
                if verified_tenant and len(analysis.sub_queries) == 1:
                    for target in targets + fallback_targets:
                        if target.product_scope_mode != "comparison":
                            target.verified_tenant = verified_tenant
                            target.review_lookup = review_lookup
                            target.review_question = review_question
                            target.review_expand = review_expand
                            target.review_io_alias = review_io_alias
                result = await retriever.search(targets, fallback_targets)
                similarities = [hit.similarity for hit in result.hits if hit.similarity is not None]
                retrieve_span.set(
                    hits=len(result.hits),
                    best_similarity=round(max(similarities), 4) if similarities else None,
                    doc_ids=list(dict.fromkeys(hit.doc_id for hit in result.hits))[:3],
                )
        except Exception:
            logger.exception("retrieval failed for task %s", task.task_id)
            return NormalizedTaskResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                metadata={"kind": task.kind.value},
                error=TaskError(
                    code="retrieval_error",
                    message="Document retrieval failed.",
                ),
            )
        return NormalizedTaskResult(
            task_id=task.task_id,
            status=TaskStatus.COMPLETED,
            content=sub_query.standalone_query,
            metadata={"kind": task.kind.value, **result.metadata},
            retrieval=RetrievalResult(task_id=task.task_id, results=[result]),
        )

    handlers: dict[str, TaskHandler] = {
        TaskKind.CHITCHAT.value: handle_direct,
        TaskKind.OUT_OF_SCOPE.value: handle_direct,
        TaskKind.NO_DOCS.value: handle_no_docs,
        TaskKind.HANDOFF.value: handle_handoff,
        # Kết quả tìm model nằm ở RunState.catalog_match; task chỉ đánh dấu đã xong.
        TaskKind.CATALOG.value: handle_direct,
    }
    if retriever is not None:
        handlers[TaskKind.RETRIEVE.value] = handle_retrieve
    return handlers
