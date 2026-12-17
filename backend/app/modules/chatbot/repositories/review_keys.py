"""Cùng tập ứng viên cho đường đọc và chọn câu sửa. Không bỏ xung đột chỉ vì một nguồn đã cũ."""

# UNION loại khóa trùng. LATERAL dùng cặp (tenant_id, knowledge_key) cho từng khóa
# hữu hạn, tránh quét toàn bộ kho cho danh sách các cách hỏi số trục cũ.
REVIEW_KEYS_SQL = """
    select v.knowledge_key from (
        select unnest(cast(:keys as text[])) as knowledge_key
        union
        select knowledge_key from crm_review_lookups
        where tenant_id=:tenant and lookup_hash=any(cast(:lookups as text[]))
    ) k
    cross join lateral (
        select a.knowledge_key from verified_answers a
        where a.tenant_id=:tenant and a.knowledge_key=k.knowledge_key
          and a.domain=:domain and a.internal_only=:internal
          and a.product_models=cast(:verified_models as text[])
        limit 1
    ) v
    limit 2
"""
