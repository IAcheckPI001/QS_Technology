-- Sau chat_history, chat_sessions và doc_chunks_v2. Chỉ backend, không cấp quyền PostgREST.
-- Một phản hồi mỗi lượt, đồng thời là nhật ký phiên bản và hàng đợi gửi CRM.
create table if not exists public.crm_reviews (
    history_id uuid primary key references public.chat_history(id),
    tenant_id text not null,
    sender_id text not null,
    action text not null check (action in ('ask','edit','confirm')),
    proposed text,
    status text not null check (status in ('pending','published','rejected','conflict')),
    reviewer_id text,
    correction text,
    knowledge_key text not null,
    base_version integer not null check (base_version >= 0),
    published_version integer,
    created_at timestamptz not null default now(),
    resolved_at timestamptz,
    delivered_at timestamptz,
    attempts integer not null default 0,
    next_attempt_at timestamptz not null default now(),
    check ((action = 'edit') = (proposed is not null)),
    check ((status = 'published') = (published_version is not null))
);
-- D-020: direct = nhân viên xuất bản, expert = chờ chuyên gia (kèm lý do khi hệ thống chuyển).
alter table public.crm_reviews add column if not exists review_route text not null default 'expert'
    check (review_route in ('direct','expert'));
alter table public.crm_reviews add column if not exists review_reason text
    check (review_reason in ('contradiction','expert_owned','source_changed','ambiguous','concurrent_update'));
drop index if exists public.crm_reviews_pending;
create index if not exists crm_reviews_expert_queue on public.crm_reviews(next_attempt_at)
    where status = 'pending' and delivered_at is null and review_route = 'expert';
create index if not exists crm_reviews_versions on public.crm_reviews(tenant_id, knowledge_key, published_version);

-- Một dòng tìm kiếm cho một nội dung. Câu hỏi dùng để embedding, đổi riêng đáp án giữ nguyên vector.
create table if not exists public.verified_answers (
    id bigint generated always as identity primary key,
    tenant_id text not null,
    knowledge_key text not null,
    version integer not null check (version > 0),
    review_id uuid not null references public.crm_reviews(history_id),
    question text not null,
    answer text not null,
    product_models text[] not null,
    domain text not null,
    internal_only boolean not null,
    sources jsonb not null,
    embedding vector(1536),
    embedding_model text,
    embed_after timestamptz not null default now(),
    embed_attempts integer not null default 0,
    updated_at timestamptz not null default now(),
    unique (tenant_id, knowledge_key),
    check ((embedding is null) = (embedding_model is null))
);
-- D-020: nhân viên không tự thay câu do chuyên gia duyệt.
alter table public.verified_answers add column if not exists approved_by text not null default 'staff'
    check (approved_by in ('staff','expert'));
create index if not exists verified_answers_vector on public.verified_answers
    using hnsw (embedding vector_cosine_ops) where embedding is not null;
create index if not exists verified_answers_due on public.verified_answers(embed_after)
    where embedding is null;
alter table public.crm_reviews enable row level security;
alter table public.verified_answers enable row level security;
revoke all on public.crm_reviews, public.verified_answers from public;

-- ID bigint có thể đổi khi nạp lại cùng tài liệu. Khóa của builder + version + hash mới là mốc.
create or replace function public.review_sources_valid(refs jsonb, audiences text[])
returns boolean language sql stable strict security invoker set search_path=pg_catalog,public as $$
    select not exists (
        select from jsonb_array_elements(refs) ref
        where not exists (
            select from public.doc_chunks_v2 d
            where d.doc_id = ref->>'doc_id' and d.chunk_key = ref->>'key'
              and d.doc_version = ref->>'version' and d.content_hash = ref->>'hash'
              and d.is_active and d.review_status='approved' and d.audience = any(audiences)
        )
    )
$$;
revoke all on function public.review_sources_valid(jsonb,text[]) from public;
