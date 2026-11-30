"""Giới hạn lượt thử của Quản lý luồng (D-016, B5): tổng số lượt thử chạy cùng lúc và số lượt của một người thử.

Lượt thử chạy chung tiến trình với chat thật và dùng chung chỗ chạy của trợ lý CRM (AGENT_MAX_CONCURRENT_RUNS),
hạn mức OpenAI, kết nối DB. Giới hạn này giữ lượt thử ở mức nhỏ; route chat thật không đi qua đây.

Không chờ: hết chỗ thì từ chối ngay (429). Chỗ giữ quá `ttl_s` được thu hồi, phòng khi stream bị bỏ mà không
chạy tới khối giải phóng (client ngắt trước khi response bắt đầu). Đếm trong một tiến trình: chạy nhiều tiến
trình thì mỗi tiến trình có giới hạn riêng.
"""

from __future__ import annotations

from collections.abc import Callable
from time import monotonic


class FlowTestSlots:
    def __init__(self, *, max_total: int, max_per_tester: int, ttl_s: float = 600.0, clock: Callable[[], float] = monotonic) -> None:
        self._max_total = max_total
        self._max_per_tester = max_per_tester
        self._ttl_s = ttl_s
        self._clock = clock
        self._held: dict[int, tuple[str, float]] = {}  # mã chỗ → (người thử, lúc giữ)
        self._next = 0

    def _expire(self) -> None:
        now = self._clock()
        for slot, (_, since) in list(self._held.items()):
            if now - since > self._ttl_s:
                del self._held[slot]

    def try_acquire(self, tester: str) -> int | None:
        """Mã chỗ nếu còn chỗ; None nếu đã đủ tổng hoặc người thử đã có lượt đang chạy."""
        self._expire()
        if len(self._held) >= self._max_total:
            return None
        if sum(1 for owner, _ in self._held.values() if owner == tester) >= self._max_per_tester:
            return None
        self._next += 1
        self._held[self._next] = (tester, self._clock())
        return self._next

    def release(self, slot: int) -> None:
        self._held.pop(slot, None)

    @property
    def in_use(self) -> int:
        self._expire()
        return len(self._held)
