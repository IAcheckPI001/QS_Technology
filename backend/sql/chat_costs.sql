-- Sau service_keys.sql, chat_sessions.sql, chat_traces.sql và chat_origin.sql.
-- Ngân sách theo tháng Việt Nam. Không trừ tiền và không thay đổi luồng chat.
create table if not exists public.chat_cost_budgets (
    tenant_id text not null,
    month_start date not null check (extract(day from month_start) = 1),
    origin text not null check (origin in ('live', 'test')),
    amount_usd numeric(12,2) not null check (amount_usd > 0 and amount_usd < 10000000000),
    updated_at timestamptz not null default now(),
    updated_by_key_id text not null,
    primary key (tenant_id, month_start, origin)
);
alter table public.chat_cost_budgets enable row level security;
revoke all on public.chat_cost_budgets from public;
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'anon') then
        revoke all on public.chat_cost_budgets from anon;
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
        revoke all on public.chat_cost_budgets from authenticated;
    end if;
end $$;

create index if not exists chat_history_costs_page_idx
    on public.chat_history (origin, created_at desc, id desc);
