"""Kiểm tĩnh SQL cột origin (D-016): repo chưa có Postgres để chạy thử nên kiểm văn bản của file SQL.

- Hàm chat_conversations_apply có hai bản (chat_conversations.sql cho môi trường mới, chat_origin.sql để nâng
  cấp môi trường đã có); áp lại file nào cũng phải ra cùng một hàm, nếu không bản cũ ghi đè bản mới.
- Mọi lệnh phải chạy lại được (deploy-rules: SQL idempotent).
- Không đặt index trên chat_history (không làm chậm việc ghi lượt chat thật).
"""

import re
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"
ORIGIN = (SQL_DIR / "chat_origin.sql").read_text(encoding="utf-8")
CONVERSATIONS = (SQL_DIR / "chat_conversations.sql").read_text(encoding="utf-8")

_APPLY = re.compile(
    r"create or replace function public\.chat_conversations_apply\(h public\.chat_history\).*?\$\$;",
    re.DOTALL,
)


def _code(sql: str) -> str:
    """Bỏ chú thích `--` và gộp khoảng trắng để so phần lệnh."""
    without_comments = "\n".join(line.split("--", 1)[0] for line in sql.splitlines())
    return re.sub(r"\s+", " ", without_comments).strip()


def _apply_function(sql: str) -> str:
    match = _APPLY.search(sql)
    assert match, "không thấy hàm chat_conversations_apply"
    return _code(match.group(0))


def test_two_copies_of_apply_function_are_identical() -> None:
    assert _apply_function(ORIGIN) == _apply_function(CONVERSATIONS)


def test_apply_function_carries_origin_with_matching_columns_and_values() -> None:
    body = _apply_function(ORIGIN)
    columns = re.search(r"insert into public\.chat_conversations as c \((.*?)\) values", body).group(1)
    values = re.search(r"\) values \((.*?)\) on conflict", body).group(1)
    column_list = [item.strip() for item in columns.split(",")]
    value_list = [item.strip() for item in re.split(r",(?![^(]*\))", values)]
    assert len(column_list) == len(value_list)
    assert value_list[column_list.index("origin")] == "h.origin"
    # Phiên thành 'test' nếu có bất kỳ lượt thử nào; không bao giờ đổi ngược về 'live'.
    assert "origin = case when c.origin = 'test' or excluded.origin = 'test' then 'test' else 'live' end" in body


def test_statements_are_idempotent() -> None:
    code = _code(ORIGIN)
    for statement in re.findall(r"add column [^,;]*", code):
        assert statement.startswith("add column if not exists"), statement
    for statement in re.findall(r"create index [^;]*", code):
        assert statement.startswith("create index if not exists"), statement
    # Ràng buộc chỉ thêm khi chưa có, dạng NOT VALID (không chặn ghi), rồi VALIDATE (chạy lại vô hại).
    assert "if not exists (select 1 from pg_constraint where conname = 'chat_history_origin_check')" in code
    assert "check (origin in ('live', 'test')) not valid" in code
    assert "validate constraint chat_history_origin_check" in code
    assert "drop " not in code
    # Lệnh đổi bảng không được xếp hàng chặn lượt chat thật quá lâu.
    assert code.startswith("set lock_timeout = '3s';")
    assert code.endswith("reset lock_timeout;")


def test_no_index_on_chat_history_and_default_is_live() -> None:
    code = _code(ORIGIN)
    assert not re.search(r"create index [^;]* on public\.chat_history\b", code)
    assert "alter table public.chat_history add column if not exists origin text not null default 'live'" in code
    assert "alter table public.chat_conversations add column if not exists origin text not null default 'live'" in code
    # Môi trường mới (chỉ áp chat_conversations.sql) cũng có đủ cột cho hàm.
    conversations = _code(CONVERSATIONS)
    assert "add column if not exists origin text not null default 'live'" in conversations
    assert "origin text not null default 'live'," in conversations
