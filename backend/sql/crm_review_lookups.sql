-- Chạy trong giao dịch với search_path đặt riêng cho schema chứa dữ liệu CRM.
do $$
begin
    if to_regclass(format('%I.verified_answers', current_schema())) is null then
        raise exception 'Missing verified_answers in current schema';
    end if;
end $$;

create table if not exists crm_review_lookups (
    tenant_id text not null,
    lookup_hash text not null check (lookup_hash ~ '^[0-9a-f]{64}$'),
    knowledge_key text not null,
    primary key (tenant_id, lookup_hash),
    foreign key (tenant_id, knowledge_key)
        references verified_answers(tenant_id, knowledge_key) on delete cascade
);
create index if not exists crm_review_lookups_target on crm_review_lookups(tenant_id, knowledge_key);
alter table crm_review_lookups enable row level security;
revoke all on crm_review_lookups from public;
do $$
begin
    if exists (select from pg_roles where rolname='anon') then
        revoke all on crm_review_lookups from anon;
    end if;
    if exists (select from pg_roles where rolname='authenticated') then
        revoke all on crm_review_lookups from authenticated;
    end if;
end $$;
