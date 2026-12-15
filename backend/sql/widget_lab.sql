-- Chỉ cho scripts.widget_lab --supabase. Chạy cả file trong một giao dịch.
-- Chỉ sao chép cấu trúc. Dùng khóa ngoại trong schema riêng, không dùng trigger của Workspace.
create schema if not exists qs_widget_lab;
revoke all on schema qs_widget_lab from public, anon, authenticated;

create table if not exists qs_widget_lab.chat_sessions (
    like public.chat_sessions including all,
    check (tenant_id is not null and tenant_id = 'qs_widget_localhost')
);
create table if not exists qs_widget_lab.chat_history (
    like public.chat_history including all,
    foreign key (session_id) references qs_widget_lab.chat_sessions(id)
);
create table if not exists qs_widget_lab.crm_reviews (
    like public.crm_reviews including all,
    foreign key (history_id) references qs_widget_lab.chat_history(id),
    check (tenant_id = 'qs_widget_localhost')
);
create table if not exists qs_widget_lab.verified_answers (
    like public.verified_answers including all,
    foreign key (review_id) references qs_widget_lab.crm_reviews(history_id),
    check (tenant_id = 'qs_widget_localhost')
);
revoke all on all tables in schema qs_widget_lab from public, anon, authenticated;
revoke all on all sequences in schema qs_widget_lab from public, anon, authenticated;
