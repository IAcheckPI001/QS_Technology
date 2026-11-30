-- Nguồn của lượt chat: 'live' (khách/nhân viên thật) hoặc 'test' (lượt thử từ màn Quản lý luồng, D-016).
-- Lịch sử hội thoại và số liệu của QS AI Workspace mặc định bỏ lượt thử. Learning không đọc chat_history
-- (đọc history_support_chat) nên không bị ảnh hưởng.
--
-- Chạy thủ công trên Supabase (SQL editor), SAU chat_conversations.sql và TRƯỚC khi chạy code có cột
-- origin trong model ChatHistory (deploy-rules: thứ tự 8). Mọi lệnh idempotent; chạy lại không lỗi.
--
-- Ảnh hưởng tới chat thật (/chat/website, /chat/crm):
--   - Thêm cột có giá trị mặc định hằng số: Postgres ≥ 11 chỉ sửa metadata, không viết lại bảng; khoá bảng
--     chat_history trong chốc lát (lượt đang ghi chờ vài ms). Nên áp lúc vắng.
--   - Ràng buộc CHECK thêm dạng NOT VALID rồi VALIDATE riêng: bước VALIDATE chỉ đọc bảng, không chặn ghi.
--   - Hàm cộng dồn chat_conversations_apply được thay; trigger gọi nó đã bắt mọi lỗi (chat_conversations.sql
--     mục 5) nên kể cả hàm lỗi, việc ghi lượt chat vẫn thành công, chỉ dòng tóm tắt bị thiếu (có warning).
--   - Không thêm index trên chat_history (không làm chậm việc ghi lượt).
--   - Lượt cũ và mọi lượt code hiện tại ghi đều nhận 'live' từ giá trị mặc định: không cần backfill hay dựng lại.
--
-- Kiểm nhanh sau khi áp (chỉ đọc):
--   select origin, count(*) from public.chat_history group by origin;         -- toàn bộ 'live'
--   select origin, count(*) from public.chat_conversations group by origin;   -- toàn bộ 'live'
--   select conname, convalidated from pg_constraint where conname = 'chat_history_origin_check';  -- true
--
-- Gỡ (code chưa dùng cột origin thì chạy được ngay; code đã dùng thì phải gỡ code trước):
--   chạy lại chat_conversations.sql bản trước thay đổi này để trả hàm chat_conversations_apply cũ, rồi
--   drop index if exists public.chat_conversations_origin_idx;
--   alter table public.chat_conversations drop column if exists origin;
--   alter table public.chat_history drop constraint if exists chat_history_origin_check;
--   alter table public.chat_history drop column if exists origin;

-- 0. Không để lệnh đổi bảng xếp hàng chặn lượt chat: chờ khoá quá 3 giây thì báo lỗi (chạy lại sau, mọi lệnh
--    idempotent) thay vì giữ hàng đợi khoá làm các lượt ghi sau phải chờ theo.
set lock_timeout = '3s';

-- 1. Cột origin của từng lượt ------------------------------------------------------------------
alter table public.chat_history
  add column if not exists origin text not null default 'live';

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'chat_history_origin_check') then
    alter table public.chat_history
      add constraint chat_history_origin_check check (origin in ('live', 'test')) not valid;
  end if;
end $$;

alter table public.chat_history validate constraint chat_history_origin_check;

-- 2. Cột origin của bảng tóm tắt (một dòng mỗi phiên) -------------------------------------------
alter table public.chat_conversations
  add column if not exists origin text not null default 'live';

-- 3. Hàm cộng dồn: mang origin sang ---------------------------------------------------------------
-- GIỮ GIỐNG HỆT bản trong chat_conversations.sql (tests/chatbot/test_sql_origin.py kiểm).
-- Phiên là 'test' nếu có bất kỳ lượt thử nào (lượt thử luôn ở phiên riêng; OR để không bao giờ lẫn lượt thử
-- vào danh sách thật).
create or replace function public.chat_conversations_apply(h public.chat_history)
returns void
language plpgsql
as $$
begin
  insert into public.chat_conversations as c (
    session_id, channel, started_at, last_message_at, last_history_id, last_query, last_status,
    question_count, cost_usd, has_handoff, has_tool_errors, product_models, ticket_id, origin, updated_at
  ) values (
    h.session_id, h.channel, h.created_at, h.created_at, h.id, h.query_origin, h.status,
    1, coalesce(h.cost_usd, 0), h.is_handoff, h.has_tool_errors, h.product_models, h.ticket_id, h.origin, now()
  )
  on conflict (session_id) do update set
    question_count  = c.question_count + 1,
    cost_usd        = c.cost_usd + excluded.cost_usd,
    started_at      = least(c.started_at, excluded.started_at),
    has_handoff     = c.has_handoff or excluded.has_handoff,
    has_tool_errors = c.has_tool_errors or excluded.has_tool_errors,
    -- Lượt mới hơn (theo created_at, bằng nhau thì theo id) thay "lượt cuối"; lượt đến muộn hơn
    -- nhưng cũ hơn (vd. ghi bằng session riêng) không ghi đè.
    last_history_id = case when (excluded.last_message_at, excluded.last_history_id) >= (c.last_message_at, c.last_history_id)
                           then excluded.last_history_id else c.last_history_id end,
    last_query      = case when (excluded.last_message_at, excluded.last_history_id) >= (c.last_message_at, c.last_history_id)
                           then excluded.last_query else c.last_query end,
    last_status     = case when (excluded.last_message_at, excluded.last_history_id) >= (c.last_message_at, c.last_history_id)
                           then excluded.last_status else c.last_status end,
    last_message_at = greatest(c.last_message_at, excluded.last_message_at),
    -- Model/ticket: chỉ thay khi lượt mới có giá trị (Python chỉ đặt ở lượt completed).
    product_models  = case when cardinality(excluded.product_models) > 0 then excluded.product_models else c.product_models end,
    ticket_id       = coalesce(excluded.ticket_id, c.ticket_id),
    origin          = case when c.origin = 'test' or excluded.origin = 'test' then 'test' else 'live' end,
    updated_at      = now();
end;
$$;

-- 4. Index: chỉ trên bảng tóm tắt, chỉ các phiên thử (ít dòng; lọc "chỉ lượt thử" ở màn Lịch sử) ----
create index if not exists chat_conversations_origin_idx
  on public.chat_conversations (last_message_at desc)
  where origin <> 'live';

reset lock_timeout;
