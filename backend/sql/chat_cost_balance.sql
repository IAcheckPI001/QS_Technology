-- After chat_costs.sql. Immutable reconciliation points and manual credits.
create table if not exists public.chat_cost_balance_entries (
    tenant_id text not null,
    event_id uuid not null,
    kind text not null check (kind in ('reconcile','topup')),
    amount_usd numeric(14,6) not null check (kind = 'reconcile' or amount_usd > 0),
    effective_at timestamptz not null,
    threshold_usd numeric(14,6) check (threshold_usd >= 0),
    recorded_at timestamptz not null default clock_timestamp(),
    key_id text not null,
    primary key (tenant_id, event_id),
    check ((kind = 'reconcile') = (threshold_usd is not null))
);
create index if not exists chat_cost_balance_timeline
    on public.chat_cost_balance_entries (tenant_id, effective_at desc);
alter table public.chat_cost_balance_entries enable row level security;
revoke all on public.chat_cost_balance_entries from public;
do $$
begin
    if exists (select from pg_roles where rolname='anon') then
        revoke all on public.chat_cost_balance_entries from anon;
    end if;
    if exists (select from pg_roles where rolname='authenticated') then
        revoke all on public.chat_cost_balance_entries from authenticated;
    end if;
end $$;
