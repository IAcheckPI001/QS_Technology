"""Filtered hybrid retrieval cho một sub-query.

Retriever điều phối: embedding câu hỏi, tra cứu từng target, fallback khi
không có chunk liên quan, tách theo model khi so sánh, hợp nhất + cắt top-k
và mở rộng chunk con sang chunk cha. Filter, vector, FTS và RRF nằm trong SQL
function match_doc_chunks; Retriever không biết SQL hay task.
"""

from dataclasses import dataclass, replace
from time import perf_counter
from typing import TYPE_CHECKING, Protocol, Sequence
from uuid import uuid4

from app.core.config import settings
from app.core.tracing import span
from app.modules.chatbot.retrieval.catalog_listing import CATALOG_LISTING, search_models
from app.modules.chatbot.retrieval.comparison import (
    comparison_context_enabled, comparison_focus, equivalent_comparison, exact_comparison, prioritize,
)
from app.modules.chatbot.retrieval.evidence import rerank
from app.modules.chatbot.retrieval.review_lookup import matches_review
from app.modules.chatbot.retrieval.table_columns import supplemental_display, trim_model_columns
from app.modules.chatbot.schemas.default import SourceMetadata
from app.modules.chatbot.schemas.system import (
    Candidate,
    ChunkHit,
    ChunkMatch,
    ChunkRecord,
    RetrievalFilters,
    RetrievalParams,
    RetrievalRequest,
    RetrievalSubQueryResult,
    RetrievalTrace,
    Scores,
)

if TYPE_CHECKING:
    from app.core.config import Settings

METHOD = "hybrid_rrf"
REJECT_BELOW_SIMILARITY = "below_similarity"
REJECT_BELOW_TOP_K = "below_top_k"
REJECT_CONTEXT_LIMIT = "context_limit"


class QueryEmbedder(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class ChunkSearchRepository(Protocol):
    async def match(
        self,
        *,
        embedding: Sequence[float],
        query_text: str,
        domain: str,
        scopes: list[str],
        models: list[str] | None,
        control_interface: list[str],
        spec_attributes: list[str],
        vector_k: int,
        fts_k: int,
        rrf_k: int,
        spec_boost: float,
        audiences: Sequence[str],
        verified_tenant: str | None = None,
        review_lookup: str | None = None,
        review_io_alias: str | None = None,
        review_question: str | None = None,
        review_expand: bool = False,
        comparison_models: list[str] | None = None,
    ) -> list[ChunkMatch]: ...

    async def fetch_by_ids(self, ids: list[int], audiences: Sequence[str], *,
                           verified_tenant: str | None = None) -> list[ChunkRecord]: ...


@dataclass(frozen=True)
class RetrieverConfig:
    vector_candidate_k: int = 20
    fts_candidate_k: int = 20
    rrf_k: int = 60
    final_chunk_top_k: int = 6
    max_context_parents: int = 5
    min_similarity: float = 0.25
    spec_boost: float = 0.005
    # So sánh nhiều model: số chunk RIÊNG của mỗi model, và số chunk chung (khớp nhiều model, vd bảng
    # chọn model) giữ thêm; thay cho top-k chung.
    # 2 + 4: quyết định tạm 2026-11-20 (kiểm thật 2 câu so sánh), cần kiểm thêm trên các câu sau.
    compare_per_model: int = 2
    compare_shared: int = 4

    @classmethod
    def from_settings(cls, settings: "Settings") -> "RetrieverConfig":
        return cls(
            vector_candidate_k=settings.retrieval_vector_candidate_k,
            fts_candidate_k=settings.retrieval_fts_candidate_k,
            rrf_k=settings.retrieval_rrf_k,
            final_chunk_top_k=settings.retrieval_final_chunk_top_k,
            max_context_parents=settings.retrieval_max_context_parents,
            min_similarity=settings.retrieval_min_similarity,
            spec_boost=settings.retrieval_spec_boost,
            compare_per_model=settings.retrieval_compare_per_model,
            compare_shared=settings.retrieval_compare_shared,
        )


@dataclass
class _SearchRun:
    request: RetrievalRequest
    models: list[str] | None
    matches: list[ChunkMatch]
    latency_ms: int


def _diverse_top(matches: list[ChunkMatch], quota: int, max_groups: int) -> list[ChunkMatch]:
    """Dành chỗ cho các ngữ cảnh khác nhau, lấp chỗ dư bằng chunk cùng cha theo thứ hạng gốc."""
    first: dict[int, int] = {}
    for i, match in enumerate(matches):
        if len(first) >= min(quota, max_groups):
            break
        first.setdefault(match.parent_id if match.parent_id is not None else match.id, i)
    selected = set(first.values())
    for i in range(len(matches)):
        if len(selected) >= quota:
            break
        selected.add(i)
    return [matches[i] for i in sorted(selected)]


# Liệt kê danh mục: mỗi dòng một chunk riêng, thêm 2 chunk chung (bảng chọn). Kiểm CRM DEV 2026-12-18: 2 chunk
# chung cho 5/6 câu đủ 7 dòng (2 câu đếm "ASTRO 6AV/H" thành dòng thứ 8); bỏ chunk chung còn 2/4 câu.
_LISTING_PER_MODEL = 1
_LISTING_SHARED = 2


def _is_comparison(runs: list["_SearchRun"]) -> bool:
    """Các lần tra cứu tách theo model (`_search_targets`): so sánh, hoặc liệt kê danh mục."""
    return len(runs) > 1 and all(run.request.product_scope_mode in ("comparison", CATALOG_LISTING)
                                 for run in runs)




class Retriever:
    def __init__(
        self,
        embedder: QueryEmbedder,
        repository: ChunkSearchRepository,
        config: RetrieverConfig | None = None,
    ) -> None:
        self._embedder = embedder
        self._repository = repository
        self._config = config or RetrieverConfig()
        # Tiêu đề cột bảng → model của registry (cắt cột thừa khi so sánh).
        from app.modules.chatbot.extraction.validate_registry import models_in_text

        self._header_models = models_in_text

    async def search(
        self,
        targets: list[RetrievalRequest],
        fallback_targets: list[RetrievalRequest] | None = None,
    ) -> RetrievalSubQueryResult:
        """Tra cứu một sub-query; mọi request phải mang cùng một câu hỏi."""
        if not targets:
            raise ValueError("retrieval requires at least one target")
        query = targets[0].queries[0]
        with span(
            "retrieval.search", "internal",
            sub_query_id=query.sub_query_id, targets=len(targets),
        ) as search_span:
            embedding = (await self._embedder.embed([query.query]))[0]

            runs = await self._search_targets(targets, embedding)
            ranked_runs = runs
            ranked = self._merge(runs)
            used_fallback = False
            if not ranked and fallback_targets:
                fallback_runs = await self._search_targets(fallback_targets, embedding)
                runs.extend(fallback_runs)
                ranked_runs = fallback_runs
                ranked = self._merge(fallback_runs)
                used_fallback = True

            # Mọi target của một sub-query cùng kênh; lấy giao để một target lệch không mở rộng quyền xem.
            audiences = sorted(set.intersection(*(set(target.audiences) for target in targets)))
            if _is_comparison(ranked_runs):
                listing = ranked_runs[0].request.product_scope_mode == CATALOG_LISTING
                kept = (self._select_comparison(ranked_runs, _LISTING_PER_MODEL, _LISTING_SHARED) if listing
                        else self._select_comparison(ranked_runs))
                tenant = ranked_runs[0].request.verified_tenant
                hits = await self._expand_parents(kept, audiences, max(len(kept), 1), verified_tenant=tenant)
                # Liệt kê cần giữ mọi cột model của bảng chọn.
                compared = set() if listing else {model for run in ranked_runs for model in run.models or []}
                hits = [
                    hit.model_copy(update={"content": trimmed})
                    if (trimmed := trim_model_columns(hit.content, compared, self._header_models)) != hit.content
                    else hit
                    for hit in hits
                ]
                if (comparison_context_enabled() and not listing and len(kept) == 2
                        and kept[0].verified_key and kept[0].verified_references):
                    # Nguồn phụ không được đứng một mình nếu bản duyệt vừa bị thu hồi.
                    primary = [h for h in hits if h.verified_key == kept[0].verified_key]
                    supplement = [h for h in hits if not h.verified_key and h.domain == "product_catalog"]
                    hits = primary
                    if primary and len(supplement) == 1:
                        extra = supplement[0]
                        ref = dict(doc_id=extra.doc_id, key=extra.chunk_key,
                                   version=extra.doc_version, hash=extra.content_hash)
                        rows = supplemental_display(extra.content, sorted(compared), primary[0].content, self._header_models)
                        if rows and ref in kept[0].verified_references:
                            hits.append(extra.model_copy(update={"content": rows}))
            else:
                # Không nâng hạng bản duyệt nếu đường đọc/sửa chưa bật kiểm điều kiện P0.
                if settings.retrieval_evidence_enabled and (
                    not targets[0].verified_tenant or settings.crm_review_semantic_key_enabled
                ):
                    with span("retrieval.rerank", "internal", candidates=len(ranked)):
                        ranked = rerank(
                            ranked, query.query, [m for run in ranked_runs for m in run.models or []],
                            section_rank=settings.retrieval_section_rank_enabled
                            and all(run.request.domain == "technical_docs" for run in ranked_runs),
                        )
                kept = _diverse_top(ranked, self._config.final_chunk_top_k, self._config.max_context_parents)
                hits = await self._expand_parents(kept, audiences, verified_tenant=targets[0].verified_tenant)
            search_span.set(
                searches=len(runs),
                relevant=len(ranked),
                hits=len(hits),
                fallback=used_fallback,
                top_score=round(max((match.vector_score for match in kept), default=0.0), 4),
            )
        context_child_ids = {chunk_id for hit in hits for chunk_id in hit.matched_chunk_ids}
        kept_ids = {str(match.id) for match in kept}

        metadata: dict[str, str] = {}
        if not hits:
            metadata["no_hits"] = "true"
        if used_fallback:
            metadata["fallback"] = "true"
        return RetrievalSubQueryResult(
            sub_query_id=query.sub_query_id,
            hits=hits,
            traces=[
                self._trace(run, iteration, kept_ids, context_child_ids)
                for iteration, run in enumerate(runs)
            ],
            metadata=metadata,
        )

    async def _search_targets(
        self,
        targets: list[RetrievalRequest],
        embedding: list[float],
    ) -> list[_SearchRun]:
        runs: list[_SearchRun] = []
        for request in targets:
            models = request.model_filter
            if request.product_scope_mode == CATALOG_LISTING and not models and len(search_models()) > 1:
                runs.extend(await self._search_listing(request, embedding))
                continue
            # So sánh: tra cứu riêng từng model để một model không chiếm hết top-k.
            if request.product_scope_mode == "comparison" and models and len(models) > 1:
                # Chỉ tra khóa chính xác của cả nhóm trong lượt SQL đầu.
                # Không ghép câu đã duyệt của model đơn vào so sánh.
                exact = (settings.retrieval_comparison_focus_enabled and settings.crm_review_comparison_exact_enabled
                         and settings.crm_review_semantic_key_enabled and request.verified_tenant
                         and exact_comparison(request))
                plain = request.model_copy(update={"verified_tenant": None}) if request.verified_tenant else request
                for index, model in enumerate(models):
                    target = (request.model_copy(update={"review_question": request.queries[0].query})
                              if exact and index == 0 else plain)
                    runs.append(await self._search_one(target, embedding, [model]))
            else:
                runs.append(await self._search_one(request, embedding, models))
        return runs

    async def _search_listing(self, request: RetrievalRequest, embedding: list[float]) -> list[_SearchRun]:
        """Liệt kê danh mục: ưu tiên câu đã duyệt cùng ý, nếu không tra riêng từng dòng của catalog.

        Bản duyệt được tra trên lần tìm không lọc model, đúng phạm vi mà `_scope` của phản hồi ghi khóa
        (model rỗng). Các lần tìm theo dòng không mang tenant duyệt và không ghi model vào trace, để
        snapshot của lượt vẫn có `product_models` rỗng như câu hỏi gốc.
        """
        if request.verified_tenant:
            learned = await self._search_one(request, embedding, None)
            if any(match.verified_key for match in learned.matches):
                return [learned.__class__(**{**learned.__dict__, "request": request.model_copy(
                    update={"product_scope_mode": "unspecified"})})]
        plain = request.model_copy(update={"verified_tenant": None, "review_lookup": None,
                                           "review_expand": False, "review_io_alias": None})
        runs = []
        for model in search_models():
            run = await self._search_one(plain, embedding, [model])
            run.models = None
            runs.append(run)
        return runs

    async def _search_one(
        self,
        request: RetrievalRequest,
        embedding: list[float],
        models: list[str] | None,
    ) -> _SearchRun:
        started = perf_counter()
        with span(
            "db.match_doc_chunks", "db",
            domain=request.domain, models=models or [], scopes=request.scopes,
        ) as match_span:
            matches = await self._repository.match(
                embedding=embedding,
                query_text=request.queries[0].query,
                domain=request.domain,
                scopes=request.scopes,
                models=models,
                control_interface=request.control_interface,
                spec_attributes=request.spec_attributes,
                vector_k=self._config.vector_candidate_k,
                fts_k=self._config.fts_candidate_k,
                rrf_k=self._config.rrf_k,
                spec_boost=self._config.spec_boost,
                audiences=request.audiences,
                **({"verified_tenant": request.verified_tenant} if request.verified_tenant else {}),
                **({"comparison_models": request.model_filter}
                   if request.verified_tenant and request.product_scope_mode == "comparison" else {}),
                **({"review_question": request.review_question}
                   if request.verified_tenant and request.review_question else {}),
                **({"review_expand": True} if request.verified_tenant and request.review_expand else {}),
                **({"review_io_alias": request.review_io_alias}
                   if request.verified_tenant and request.review_io_alias else {}),
                **({"review_lookup": request.review_lookup} if request.verified_tenant and request.review_lookup else {}),
            )
            if request.verified_tenant and request.product_scope_mode == "comparison":
                matches = [m for m in matches if not m.verified_key or
                           (m.verified_exact and m.verified_question and request.review_question and
                            equivalent_comparison(m.verified_question, request.review_question,
                                                  request.model_filter or []))]
            elif request.verified_tenant:
                # Nếu có nhiều câu đã xác nhận gần nhau, không lựa ngẫu nhiên theo thứ tự ANN.
                learned = [m for m in matches if m.verified_key and m.verified_question
                           and ((settings.crm_review_semantic_key_enabled and m.verified_exact) or matches_review(
                               request.queries[0].query, m.verified_question,
                               models=list(models or []), similarity=m.vector_score, expand=request.review_expand))]
                matches = [m for m in matches if not m.verified_key]
                if len(learned) == 1:
                    matches.extend(learned)
            match_span.set(rows=len(matches))
        return _SearchRun(
            request=request,
            models=models,
            matches=matches,
            latency_ms=int((perf_counter() - started) * 1000),
        )

    def _select_comparison(self, runs: list[_SearchRun], per_model: int | None = None,
                           shared_base: int | None = None) -> list[ChunkMatch]:
        """Chunk giữ lại khi so sánh n model (mỗi run là một model).

        Chunk khớp ở từ hai run trở lên là chunk chung (vd bảng chọn model nhiều cột): chúng hay có
        điểm cao ở mọi run và chiếm hết hạn mức, đẩy chunk riêng của từng model (tổng quan, thông số)
        ra ngoài (kiểm thật 2026-11-20: thiếu số trục). Vì vậy mỗi model có `compare_per_model` chunk
        RIÊNG, xen kẽ theo model; chunk chung có hạn mức riêng `compare_shared`, cộng thêm phần hạn
        mức riêng chưa dùng.
        """
        per_run = [
            sorted(
                (match for match in run.matches if self._relevant(match)),
                key=lambda match: match.fused_score,
                reverse=True,
            )
            for run in runs
        ]
        seen_in: dict[int, int] = {}
        for items in per_run:
            for match_id in {match.id for match in items}:
                seen_in[match_id] = seen_in.get(match_id, 0) + 1
        own = [[match for match in items if seen_in[match.id] == 1] for items in per_run]
        shared_best: dict[int, ChunkMatch] = {}
        for items in per_run:
            for match in items:
                if seen_in[match.id] > 1 and (
                    match.id not in shared_best or match.fused_score > shared_best[match.id].fused_score
                ):
                    shared_best[match.id] = match
        shared = sorted(shared_best.values(), key=lambda match: match.fused_score, reverse=True)

        if settings.retrieval_comparison_focus_enabled and per_model is None:
            exact = [m for items in own for m in items if m.verified_key and m.verified_exact]
            if len(exact) == 1:
                if comparison_context_enabled() and comparison_focus(runs[0].request).mode == "overview":
                    # Chỉ lấy bảng đã được bản duyệt tham chiếu và có mặt trong kết quả thật.
                    # Đối chiếu lại hash sau fetch. Không cấp thêm lượt tra hoặc thay bản duyệt.
                    refs = {(r.get("doc_id"), r.get("key"), r.get("version")) for r in exact[0].verified_references}
                    for group in per_run:
                        for item in group:
                            if (not item.parent_id and not item.verified_key
                                    and (item.doc_id, item.chunk_key, item.doc_version) in refs
                                    and supplemental_display(item.content, runs[0].request.model_filter or [],
                                                             exact[0].content, self._header_models)):
                                return [exact[0], item]
                return exact
            focus = comparison_focus(runs[0].request)
            own = [prioritize(items, focus) for items in own]
            shared = prioritize(shared, focus)

        quota = self._config.compare_per_model if per_model is None else per_model
        own = [_diverse_top(items, quota, quota) for items in own]
        kept: list[ChunkMatch] = []
        for position in range(quota):
            kept.extend(items[position] for items in own if position < len(items))
        unused = quota * len(runs) - len(kept)
        shared_quota = (self._config.compare_shared if shared_base is None else shared_base) + unused
        kept.extend(_diverse_top(shared, shared_quota, shared_quota))
        return kept

    def _relevant(self, match: ChunkMatch) -> bool:
        return match.vector_score >= self._config.min_similarity

    def _merge(self, runs: list[_SearchRun]) -> list[ChunkMatch]:
        """Gộp kết quả các lần tra cứu, dedupe theo id và giữ điểm fused cao nhất.

        Các lần tra cứu theo từng model được xen kẽ (round-robin) để top-k chia
        đều giữa các model khi so sánh. Ngoài so sánh, kết quả của target có
        `boost` được cộng điểm khi xếp chung (target chính của luật định tuyến).
        """
        per_run = [
            sorted(
                (match for match in run.matches if self._relevant(match)),
                key=lambda match: match.fused_score,
                reverse=True,
            )
            for run in runs
        ]
        if _is_comparison(runs):
            ordered: list[ChunkMatch] = []
            for position in range(max((len(items) for items in per_run), default=0)):
                ordered.extend(items[position] for items in per_run if position < len(items))
        else:
            scored = sorted(
                (
                    (match.fused_score + run.request.boost, match)
                    for run, items in zip(runs, per_run)
                    for match in items
                ),
                key=lambda pair: pair[0],
                reverse=True,
            )
            ordered = [match for _, match in scored]

        seen: set[int] = set()
        merged: list[ChunkMatch] = []
        for match in ordered:
            if match.id in seen:
                continue
            seen.add(match.id)
            merged.append(match)
        return merged

    async def _expand_parents(
        self, kept: list[ChunkMatch], audiences: Sequence[str], max_groups: int | None = None,
        *, verified_tenant: str | None = None,
    ) -> list[ChunkHit]:
        """Gom chunk con theo chunk cha, giữ thứ tự xếp hạng của chunk con tốt nhất."""
        limit = max_groups if max_groups is not None else self._config.max_context_parents
        groups: dict[int, list[ChunkMatch]] = {}
        for match in kept:
            context_id = match.parent_id if match.parent_id is not None else match.id
            if context_id not in groups and len(groups) >= limit:
                continue
            groups.setdefault(context_id, []).append(match)

        # Fetch cả chunk context không có cha: match_doc_chunks không trả
        # domain/scopes/control_interface/spec_attributes của chunk.
        fetch_ids = list(dict.fromkeys(
            [*groups.keys(), *(m.id for group in groups.values() for m in group)]
        ))
        with span("db.fetch_chunks", "db", ids=len(fetch_ids)):
            options = {"verified_tenant": verified_tenant} if verified_tenant else {}
            records = {
                record.id: record
                for record in await self._repository.fetch_by_ids(fetch_ids, audiences, **options)
            }

        hits: list[ChunkHit] = []
        for context_id, matches in groups.items():
            # match và fetch không chung transaction. Chỉ tin các dòng vẫn còn hợp lệ ở lần đọc sau.
            matches = [m for m in matches if (row := records.get(m.id)) is not None
                       and (row.doc_id, row.doc_version, row.parent_id, row.chunk_key, row.content)
                       == (m.doc_id, m.doc_version, m.parent_id, m.chunk_key, m.content)]
            if not matches:
                continue
            best = matches[0]
            record = records.get(context_id)
            if record is None or (record.doc_id, record.doc_version) != (best.doc_id, best.doc_version):
                record = records[best.id]
                matches = [best]
            else:
                matches = [m for m in matches if (m.doc_id, m.doc_version) == (record.doc_id, record.doc_version)]
            hits.append(ChunkHit(
                chunk_id=str(record.id),
                verified_key=record.verified_key,
                verified_exact_question=best.verified_question if best.verified_exact else None,
                verified_by=record.verified_by,
                verified_at=record.verified_at,
                matched_chunk_ids=[str(match.id) for match in matches],
                matched_chunk_keys={str(m.id): m.chunk_key for m in matches if m.chunk_key},
                doc_id=record.doc_id,
                doc_title=record.doc_title,
                doc_version=record.doc_version,
                chunk_key=record.chunk_key,
                content_hash=record.content_hash,
                section_title=record.section_title,
                section_path=record.section_path,
                page_start=record.page_start,
                page_end=record.page_end,
                content=record.content,
                assets=record.assets,
                domain=record.domain,
                scopes=record.scopes,
                control_interface=record.control_interface,
                spec_attributes=record.spec_attributes,
                score=best.fused_score,
                similarity=round(max(match.vector_score for match in matches), 4),
            ))
        return hits

    def _trace(
        self,
        run: _SearchRun,
        iteration: int,
        kept_ids: set[str],
        context_child_ids: set[str],
    ) -> RetrievalTrace:
        request = run.request
        candidates = []
        for match in run.matches:
            chunk_id = str(match.id)
            if not self._relevant(match):
                reject_reason: str | None = REJECT_BELOW_SIMILARITY
            elif chunk_id not in kept_ids:
                reject_reason = REJECT_BELOW_TOP_K
            elif chunk_id not in context_child_ids:
                reject_reason = REJECT_CONTEXT_LIMIT
            else:
                reject_reason = None   # được chọn; ExecutionStage gán source_id
            candidates.append(Candidate(
                chunk_id=chunk_id,
                scores=Scores(
                    keyword=match.keyword_score,
                    vector=match.vector_score,
                    fused=match.fused_score,
                ),
                metadata=source_metadata(match),
                reject_reason=reject_reason,
            ))
        return RetrievalTrace(
            retrieval_id=uuid4().hex,
            iteration=iteration,
            query=request.queries[0].query,
            method=METHOD,
            params=RetrievalParams(
                top_k=self._config.vector_candidate_k,
                rerank_top_n=self._config.final_chunk_top_k,
                filters=RetrievalFilters(
                    domain=request.domain,
                    scopes=request.scopes,
                    product_models=run.models,
                    control_interface=request.control_interface,
                    spec_attributes=request.spec_attributes,
                ),
            ),
            candidates=candidates,
            latency_ms=run.latency_ms,
        )


def source_metadata(record: ChunkRecord | ChunkHit) -> SourceMetadata:
    page = record.page_start if record.page_start and record.page_start >= 1 else None
    section = " › ".join(record.section_path) if record.section_path else record.section_title
    return SourceMetadata(
        doc_id=record.doc_id,
        version=1,
        title=record.section_title,
        page=page,
        section=section,
    )
