-- Chỉ CRM DEV, sau crm_widget_dev.sql. Chạy trong một giao dịch.
create unlogged table if not exists qs_crm_dev.crm_review_drafts (
    draft_id uuid primary key,
    tenant_id text not null check (tenant_id = 'qs_crm_dev'),
    actor text not null,
    history_id uuid not null references qs_crm_dev.chat_history(id) on delete cascade,
    queued boolean not null,
    expert boolean not null,
    knowledge_key text not null,
    base_version integer not null check (base_version >= 0),
    ambiguous boolean not null,
    revision integer not null default 0,
    digest text,
    answer text,
    vector_json jsonb,
    generating uuid,
    consumed boolean not null default false,
    expires_at timestamptz not null default clock_timestamp() + interval '30 minutes',
    unique(tenant_id,actor,history_id,queued)
);
create index if not exists crm_review_drafts_expiry on qs_crm_dev.crm_review_drafts(expires_at);
alter table qs_crm_dev.crm_review_drafts enable row level security;
revoke all on qs_crm_dev.crm_review_drafts from public, anon, authenticated;
