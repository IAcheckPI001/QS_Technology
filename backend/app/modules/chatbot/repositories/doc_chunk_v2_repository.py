"""Truy vấn bảng `doc_chunks_v2` qua `match_doc_chunks_v2` (D-009, `backend/sql/doc_chunks_v2.sql`).

Retriever của dịch vụ chat (luồng website và tool `product_docs_ask` của agent) dùng repository này với
`MatchV2Options(approved_only=settings.retrieval_approved_only)` (bước 6 của D-009). Công cụ đánh giá
(`evals/run_retrieval_eval.py`) dùng cùng repository với các biến thể của `MatchV2Options` và
`approved_only=False`. Giao diện `ChunkSearchRepository` không đổi nên `Retriever` dùng được nguyên vẹn.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.util.embeddings import vector_literal
from app.util.knowledge_key import knowledge_key
from app.modules.chatbot.repositories.session_factory import SessionFactoryMixin
from app.modules.chatbot.repositories.review_keys import REVIEW_KEYS_SQL
from app.modules.chatbot.retrieval import review_paraphrase
from app.modules.chatbot.retrieval.review_lookup import candidate_keys, scoped_lookup

from app.modules.chatbot.retrieval.comparison import comparison_aliases_enabled, comparison_context_enabled
from app.modules.chatbot.retrieval.fts_query import clean_fts_query
from app.modules.chatbot.schemas.system import ChunkMatch, ChunkRecord

_MATCH_SQL = text("""
    select * from match_doc_chunks_v2(
        cast(cast(:embedding as text) as vector),
        :query_text,
        :domain,
        p_scopes => cast(:scopes as text[]),
        p_models => cast(:models as text[]),
        p_control_interface => cast(:control_interface as text[]),
        p_spec_attributes => cast(:spec_attributes as text[]),
        p_codes => cast(:codes as text[]),
        p_chunk_types => cast(:chunk_types as text[]),
        vector_k => :vector_k,
        fts_k => :fts_k,
        code_k => :code_k,
        rrf_k => :rrf_k,
        spec_boost => :spec_boost,
        type_boost => :type_boost,
        p_approved_only => :approved_only,
        p_include_parents => :include_parents,
        p_unaccent => :unaccent,
        vector_weight => :vector_weight,
        fts_weight => :fts_weight,
        code_weight => :code_weight,
        p_scope_mode => :scope_mode,
        scope_boost => :scope_boost,
        p_audiences => cast(:audiences as text[])
    )
""")

_FETCH_SQL = text("""
    select id, parent_id, doc_id, doc_title, doc_version, chunk_key, content_hash, section_title, section_path,
           page_start, page_end, content, assets,
           domain, scopes, control_interface, spec_attributes
    from doc_chunks_v2
    where id = any(cast(:ids as bigint[])) and is_active
      and audience = any(cast(:audiences as text[]))
      and (not :approved_only or review_status = 'approved')
""")

# Cùng một round trip với match/fetch tài liệu. ID âm chỉ trong retrieval để không lẫn bigint của tài liệu.
# Kiểm lại mọi tham chiếu khi lấy context, kể cả tài liệu bị thay bằng bản có cùng id.
_VERIFIED_FILTER = """
    v.tenant_id = :tenant and (not v.internal_only or 'internal' = any(cast(:audiences as text[])))
    and review_sources_valid(v.sources,cast(:audiences as text[]))
"""
_VERIFIED_COLUMNS = """
    -v.id as id, v.knowledge_key as verified_key, v.knowledge_key as chunk_key, v.question as verified_question,
    v.approved_by as verified_by, v.updated_at as verified_at,
    'verified:' || v.id as doc_id, v.version::text as doc_version, v.domain,
    'Đã xác nhận · ' || v.question as section_title, v.answer as content
"""
_VECTOR = "cast(cast(:embedding as text) as vector)"


def _widget_match(semantic: bool, *, exact_only=False, group_keys=False, references=False):
    # Khi tắt không tham chiếu bảng ánh xạ. Khi có xung đột chỉ trả tài liệu.
    candidates = f"matched as materialized ({REVIEW_KEYS_SQL})," if semantic else ""
    exact = ("v.knowledge_key=(select min(knowledge_key) from matched having count(*)=1)"
             if semantic else "v.knowledge_key=:knowledge_key")
    if exact_only and not group_keys:
        exact += " and v.knowledge_key=:knowledge_key and v.question=:review_question"
    return text(f"""
    with {candidates} exact as (
        select {_VERIFIED_COLUMNS}, {"v.sources as verified_references," if references else ""}
               true as verified_exact, 1.0 as vector_score, 1.0 as fused_score
        from verified_answers v where {exact} and {_VERIFIED_FILTER}
    ), nearest as materialized (
        select {_VERIFIED_COLUMNS}, v.sources, 1-(v.embedding <=> {_VECTOR}) as vector_score, 0.035 as fused_score
        from verified_answers v where {"false and" if exact_only else ""} not exists(select from {"matched" if semantic else "exact"})
          and v.embedding is not null and v.embedding_model=:embedding_model
          and v.domain=:domain and v.product_models=cast(:verified_models as text[])
          and v.internal_only=:internal and v.tenant_id=:tenant
        order by v.embedding <=> {_VECTOR} limit 8
    )
    select to_jsonb(e) as payload from exact e
    union all select to_jsonb(d) from ({_MATCH_SQL.text}) d where not exists(select from exact)
    union all select to_jsonb(s)-'sources' from nearest s where s.vector_score>=:minimum
        and review_sources_valid(s.sources,cast(:audiences as text[]))
    """)


_WIDGET_MATCH = _widget_match(False)
_WIDGET_LOOKUP = _widget_match(True)
_WIDGET_GROUP_KEYS = _widget_match(True, exact_only=True, group_keys=True)
_WIDGET_GROUP_CONTEXT = _widget_match(True, exact_only=True, group_keys=True, references=True)
_WIDGET_FOLLOWUP = _widget_match(True, exact_only=True)
_WIDGET_FETCH = text(f"""
    select to_jsonb(d) as payload from ({_FETCH_SQL.text}) d
    union all select to_jsonb(s) from (
        select {_VERIFIED_COLUMNS} from verified_answers v
        where v.id=any(cast(:verified_ids as bigint[])) and {_VERIFIED_FILTER}
    ) s
""")

# Model có chunk tài liệu kỹ thuật đang hoạt động: coverage `technical_docs` của registry nạp lúc khởi động
# (`extraction/registry.extend_technical_coverage`), cùng điều kiện approved với lúc tìm. Registry dùng chung mọi
# kênh nên chỉ tính chunk `public`: model chỉ có tài liệu nội bộ không được website coi là "có tài liệu".
_TECHNICAL_MODELS_SQL = text("""
    select distinct unnest(product_models) as model
    from doc_chunks_v2
    where is_active and domain = 'technical_docs' and audience = 'public'
      and (not :approved_only or review_status = 'approved')
    order by model
""")

# Mặc định hẹp nhất: gọi mà quên truyền thì không lộ chunk nội bộ (`retrieval/audience.py` trả tập theo kênh).
DEFAULT_AUDIENCES: tuple[str, ...] = ("public",)


def _row(row: Mapping[str, Any]) -> dict[str, Any]:
    data = dict(row)
    if "payload" in data:
        payload = data["payload"]
        data = json.loads(payload) if isinstance(payload, str) else payload
    # text() không gắn kiểu cột nên jsonb có thể về dạng chuỗi tùy driver.
    if isinstance(data.get("assets"), str):
        data["assets"] = json.loads(data["assets"])
    return data


@dataclass(frozen=True)
class MatchV2Options:
    """Tham số riêng của `match_doc_chunks_v2`. Mặc định = hành vi production (chỉ chunk approved, không
    tìm cha, không nhánh mã, không bỏ dấu, không cộng điểm loại, **làm sạch câu FTS**, **scope cộng điểm 0,003**).

    Toma 2026-11-13: bật `fts_clean` (eval 14 câu: MRR core 0,643 → 0,861, không câu nào tụt) nhưng tiếp tục đo song
    song với câu hỏi đa dạng; trọng số giữ 1 (giảm FTS có hại).
    Toma 2026-11-14 (R-2): scope cộng điểm 0,003 thay cho lọc cứng — intent do LLM chọn hay sai scope, lọc cứng làm
    mất chunk đúng (40 câu web2: recall@5 0,735 → 0,853). Khi intent chắc chắn đúng thì lọc vẫn nhỉnh hơn (S8)."""

    codes: tuple[str, ...] = ()
    chunk_types: tuple[str, ...] = ()
    code_k: int = 20
    type_boost: float = 0.0
    approved_only: bool = True
    include_parents: bool = False
    unaccent: bool = False
    # R-4: trọng số từng nhánh khi trộn RRF; làm sạch câu FTS (bỏ model, từ phổ biến — `retrieval/fts_query.py`).
    vector_weight: float = 1.0
    fts_weight: float = 1.0
    code_weight: float = 1.0
    fts_clean: bool = True
    # R-2: "filter" = scope là bộ lọc cứng (như cũ); "boost" = không lọc, cộng `scope_boost` cho chunk đúng scope.
    scope_mode: str = "boost"
    scope_boost: float = 0.003

    def with_(self, **changes: Any) -> MatchV2Options:
        return replace(self, **changes)


class DocChunkV2Repository(SessionFactoryMixin):
    """Mỗi lời gọi mở session riêng (các task retrieve chạy song song)."""

    def __init__(self, options: MatchV2Options | None = None,
                 session_factory: Callable[[], AsyncSession] | None = None) -> None:
        self.options = options or MatchV2Options()
        self._session_factory = session_factory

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
        audiences: Sequence[str] = DEFAULT_AUDIENCES,
        verified_tenant: str | None = None,
        review_lookup: str | None = None,
        review_io_alias: str | None = None,
        review_question: str | None = None,
        review_expand: bool = False,
        comparison_models: list[str] | None = None,
    ) -> list[ChunkMatch]:
        o = self.options
        if o.scope_mode not in ("filter", "boost"):
            raise ValueError(f"scope_mode lạ: {o.scope_mode}")
        # Lọc tài liệu theo từng model, tra đúng khóa duyệt của toàn bộ nhóm so sánh.
        if comparison_models and not (review_question and verified_tenant and settings.crm_review_semantic_key_enabled):
            raise ValueError("comparison reviews require an exact question")
        verified_models = sorted(set(comparison_models or models or []))
        # Các phiên bản catalog đã nạp còn lưu tag 10i theo tiêu đề in của dòng Astro 10i.
        if domain == "product_catalog" and models and "10iV" in models and "10i" not in models:
            models = [*models, "10i"]
        params: dict[str, Any] = {
            "embedding": vector_literal(embedding),
            # Chỉ nhánh FTS dùng query_text; embedding đã tính trên câu gốc.
            "query_text": clean_fts_query(query_text, models or []) if o.fts_clean else query_text,
            "domain": domain,
            "scopes": scopes or None,
            "models": models or None,
            "control_interface": control_interface or None,
            "spec_attributes": spec_attributes or None,
            "codes": list(o.codes) or None,
            "chunk_types": list(o.chunk_types) or None,
            "vector_k": vector_k,
            "fts_k": fts_k,
            "code_k": o.code_k,
            "rrf_k": rrf_k,
            "spec_boost": spec_boost,
            "type_boost": o.type_boost,
            "approved_only": o.approved_only,
            "include_parents": o.include_parents,
            "unaccent": o.unaccent,
            "vector_weight": o.vector_weight,
            "fts_weight": o.fts_weight,
            "code_weight": o.code_weight,
            "scope_mode": o.scope_mode,
            "scope_boost": o.scope_boost,
            "audiences": list(audiences),
        }
        stmt = _MATCH_SQL
        if verified_tenant:
            stmt = _WIDGET_MATCH
            internal = "internal" in audiences
            params.update(tenant=verified_tenant, internal=internal, verified_models=verified_models,
                          knowledge_key=knowledge_key(query_text, domain, verified_models, internal),
                          embedding_model=settings.embedding_model, minimum=settings.crm_review_similarity)
            if settings.crm_review_semantic_key_enabled:
                stmt = _WIDGET_LOOKUP
                lookup = scoped_lookup(review_lookup, domain, verified_models, internal)
                if lookup and review_expand and review_paraphrase.enabled():
                    params["minimum"] = review_paraphrase.CANDIDATE_FLOOR
                lookups = [lookup] if lookup else []
                if lookup and review_io_alias and settings.crm_review_io_alias_enabled and domain == "technical_docs":
                    lookups.append(scoped_lookup(review_io_alias, domain, verified_models, internal))
                params.update(keys=candidate_keys(query_text, domain, verified_models, internal, lookup),
                              lookups=lookups)
                if comparison_models and comparison_aliases_enabled() and len(params["keys"]) > 1:
                    # REVIEW_KEYS_SQL kiểm duy nhất, đúng tenant, model và quyền. Tắt nhánh ANN.
                    params["lookups"] = []
                    stmt = _WIDGET_GROUP_CONTEXT if comparison_context_enabled() else _WIDGET_GROUP_KEYS
                elif review_question:
                    stmt = _WIDGET_FOLLOWUP
                    key = knowledge_key(review_question, domain, verified_models, internal)
                    params.update(keys=[key], knowledge_key=key, lookups=[], review_question=review_question)
        async with self._session() as session:
            result = await session.execute(stmt, params)
            # Hàm v2 trả thêm cột (doc_title, trang in) mà ChunkMatch chưa dùng.
            fields = ChunkMatch.model_fields
            return [ChunkMatch.model_validate({k: v for k, v in _row(row).items() if k in fields})
                    for row in result.mappings()]

    async def fetch_by_ids(
        self, ids: list[int], audiences: Sequence[str] = DEFAULT_AUDIENCES,
        *, verified_tenant: str | None = None,
    ) -> list[ChunkRecord]:
        if not ids:
            return []
        params = {"ids": ids, "approved_only": self.options.approved_only, "audiences": list(audiences)}
        verified_ids = [-i for i in ids if i < 0] if verified_tenant else []
        if verified_ids:
            params.update(tenant=verified_tenant, verified_ids=verified_ids)
        async with self._session() as session:
            result = await session.execute(_WIDGET_FETCH if verified_ids else _FETCH_SQL, params)
            fields = ChunkRecord.model_fields
            return [ChunkRecord.model_validate({k: v for k, v in _row(row).items() if k in fields})
                    for row in result.mappings()]

    async def technical_docs_models(self) -> list[str]:
        """Model có chunk `technical_docs` đang hoạt động, theo cùng `approved_only` của repository."""
        async with self._session() as session:
            result = await session.execute(_TECHNICAL_MODELS_SQL, {"approved_only": self.options.approved_only})
            return [row["model"] for row in result.mappings()]
