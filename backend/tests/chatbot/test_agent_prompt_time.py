"""`<today>` trước guide, `<now>` ở cuối: phần đầu prompt chỉ đổi theo ngày (prompt cache, LC-23)."""

from datetime import UTC, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from app.modules.chatbot.agent.prompts import build_system_prompt

VN = ZoneInfo("Asia/Ho_Chi_Minh")
TOOL = SimpleNamespace(name="crm_query", guide="hướng dẫn dài")


def _prompt(moment: datetime) -> str:
    return build_system_prompt(moment.astimezone(VN), "vi", [TOOL], session_state="facts")


def test_prefix_is_identical_within_a_day_and_time_is_last():
    first = _prompt(datetime(2026, 12, 11, 2, 5, tzinfo=UTC))     # 09:05 giờ Việt Nam
    later = _prompt(datetime(2026, 12, 11, 9, 47, tzinfo=UTC))    # 16:47 giờ Việt Nam
    head = first[: first.index("<now>")]
    assert head == later[: later.index("<now>")]
    assert "<today>2026-12-11 UTC+07:00</today>" in head
    assert head.index("<today>") < head.index("<tool_guides>")
    assert first.endswith("<now>2026-12-11T09:05+07:00</now>")
    assert later.endswith("<now>2026-12-11T16:47+07:00</now>")


def test_date_follows_vietnam_day_not_utc_day():
    # 23:30 UTC ngày 10 là 06:30 ngày 11 ở Việt Nam.
    prompt = _prompt(datetime(2026, 12, 10, 23, 30, tzinfo=UTC))
    assert "<today>2026-12-11 UTC+07:00</today>" in prompt
    assert prompt.endswith("<now>2026-12-11T06:30+07:00</now>")
