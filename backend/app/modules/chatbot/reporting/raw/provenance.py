"""P4: nguồn gốc và loại định danh của giá trị filter `crm_query` (đo ở chế độ log trước, chặn sau).

Lỗi quan sát 2026-11-28: LLM bịa UUID khách (1.3), tự suy username từ họ tên (1.5), lấy `support_cases.id`
làm `customers.id` (3.3). Cả ba cho kết quả rỗng rồi bị diễn giải thành "không có dữ liệu".

Quy tắc bản đầu (chỉ `eq` và `in`, chỉ cột uuid và cột `username`):
- Giá trị phải có bằng chứng ở TRƯỜNG định danh có cấu trúc: cột uuid/username trong output `crm_query` của chính lượt
  này, thực thể trong `facts` của phiên (id + `keys.username`), hoặc UUID/username người dùng gõ trong tin nhắn của
  lượt này. Ghi chú tự do và chính argument của LLM không phải bằng chứng.
- Bằng chứng mang LOẠI định danh = bảng mà id trỏ tới (`id` của bảng T → T; khoá ngoại → bảng đích; cột người không
  khoá ngoại → `auth_users`). Cột đích có loại X thì giá trị phải từng xuất hiện với loại X: `user_profiles.user_id` là
  id `auth_users` hợp lệ cho `customers.assigned_sales_id`, còn `support_cases.id` không dùng được cho `customers.id`.
- Loại chưa biết (khoá ngoại chưa khai báo, UUID người dùng gõ) chỉ yêu cầu có nguồn, không chặn vì không tương thích.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from .hints import PERSON_COLUMNS_WITHOUT_FK
from .policy import PathError, RelationTarget, ColumnType, check_path

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
USERNAME = "username"
UNKNOWN = "?"                      # cột uuid không biết bảng đích; UUID người dùng gõ
GUARDED_OPS = frozenset({"eq", "in"})
MAX_EVIDENCE = 5000                # trần số giá trị giữ trong một lượt

UNSOURCED = "unsourced"
INCOMPATIBLE = "incompatible"
USERNAME_UNSOURCED = "username_unsourced"


def column_kind(
    dataset: str, path: str, relation_target: RelationTarget, column_type: ColumnType,
) -> str | None:
    """Loại định danh của cột `path` (từ `dataset`): tên bảng mà id trỏ tới, USERNAME, UNKNOWN; None = không phải
    cột định danh."""
    try:
        table = check_path(dataset, path, relation_target)
    except PathError:
        return None
    column = path.split(".")[-1]
    if column == USERNAME:
        return USERNAME
    if column_type(table, column) != "uuid":
        return None
    if column == "id":
        return table
    target = relation_target(table, column)
    if target:
        return target
    if column in PERSON_COLUMNS_WITHOUT_FK.get(table, ()):
        return "auth_users"
    return UNKNOWN


@dataclass
class Evidence:
    """Bằng chứng định danh: giá trị (chữ thường) → các loại; username (chữ thường)."""

    ids: dict[str, set[str]] = field(default_factory=dict)
    usernames: set[str] = field(default_factory=set)

    def add(self, value: object, kind: str) -> None:
        if not isinstance(value, str) or not value:
            return
        if kind == USERNAME:
            if len(self.usernames) < MAX_EVIDENCE:
                self.usernames.add(value.lower())
        elif UUID_RE.fullmatch(value) and (value.lower() in self.ids or len(self.ids) < MAX_EVIDENCE):
            self.ids.setdefault(value.lower(), set()).add(kind)

    def merge(self, other: "Evidence") -> None:
        for value, kinds in other.ids.items():
            for kind in kinds:
                self.add(value, kind)
        for name in other.usernames:
            self.add(name, USERNAME)


def rows_evidence(
    dataset: str,
    columns: Sequence[str],
    rows: Iterable[dict[str, Any]],
    relation_target: RelationTarget,
    column_type: ColumnType,
) -> Evidence:
    """Bằng chứng từ các dòng output (trường định danh theo cột đã chọn/nhóm)."""
    kinds = {name: column_kind(dataset, name, relation_target, column_type) for name in columns}
    kinds = {name: kind for name, kind in kinds.items() if kind is not None}
    evidence = Evidence()
    if not kinds:
        return evidence
    for row in rows:
        for name, kind in kinds.items():
            evidence.add(row.get(name), kind)
    return evidence


def facts_evidence(facts: Any, owner: str | None) -> Evidence:
    """Bằng chứng từ `facts` của phiên: id theo loại thực thể và `keys.username`. Phiên đổi nhân viên thì bỏ."""
    evidence = Evidence()
    if facts is None or (facts.owner is not None and facts.owner != owner):
        return evidence
    for entity in facts.entities:
        kind = "auth_users" if entity.kind == "person" else entity.table or UNKNOWN
        if entity.kind == "customer":
            kind = "customers"
        if entity.id:
            evidence.add(entity.id, kind)
        if entity.keys.get("username"):
            evidence.add(entity.keys["username"], USERNAME)
    return evidence


def text_evidence(text: str) -> Evidence:
    """UUID và địa chỉ giống username người dùng gõ trong tin nhắn của lượt này (loại UNKNOWN: không chứng minh bảng)."""
    evidence = Evidence()
    for value in UUID_RE.findall(text or ""):
        evidence.add(value, UNKNOWN)
    for value in _EMAIL_RE.findall(text or ""):
        evidence.add(value, USERNAME)
    return evidence


@dataclass(frozen=True)
class Violation:
    field: str
    op: str
    position: int | None          # vị trí phần tử trong `in` (từ 0); None với `eq`
    reason: str
    expected: str | None = None   # loại định danh của cột đích
    seen: tuple[str, ...] = ()    # loại đã thấy cho giá trị này

    def label(self) -> str:
        where = f"[{self.position}]" if self.position is not None else ""
        return f"{self.field}{where}:{self.reason}"


def _values(value: object) -> list[str]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str)]
    return [value] if isinstance(value, str) else []


def check_filters(
    filters: Sequence[Any],
    dataset: str,
    evidence: Evidence,
    relation_target: RelationTarget,
    column_type: ColumnType,
) -> list[Violation]:
    """Vi phạm của các filter `eq`/`in` trên cột uuid hoặc username; filter khác bỏ qua."""
    found: list[Violation] = []
    for item in filters:
        if item.op not in GUARDED_OPS:
            continue
        expected = column_kind(dataset, item.field, relation_target, column_type)
        if expected is None:
            continue
        for position, value in enumerate(_values(item.value)):
            spot = position if item.op == "in" else None
            if expected == USERNAME:
                if value.lower() not in evidence.usernames:
                    found.append(Violation(item.field, item.op, spot, USERNAME_UNSOURCED, USERNAME))
                continue
            seen = evidence.ids.get(value.lower())
            if not seen:
                found.append(Violation(item.field, item.op, spot, UNSOURCED, expected))
            elif expected != UNKNOWN and UNKNOWN not in seen and expected not in seen:
                found.append(Violation(item.field, item.op, spot, INCOMPATIBLE, expected, tuple(sorted(seen))))
    return found


def describe(violations: Sequence[Violation]) -> str:
    """Lý do gửi lại cho LLM: nêu cột, vị trí, loại; không có giá trị filter."""
    parts: list[str] = []
    for item in violations[:5]:
        where = f" value #{item.position + 1}" if item.position is not None else ""
        if item.reason == USERNAME_UNSOURCED:
            parts.append(
                f"{item.field}{where}: this username is not from a tool result, session_state or the user's message; "
                "never derive a username from a name. Use the user id kept in session_state, or look the person up "
                "in user_profiles (first_name contains) first",
            )
        elif item.reason == UNSOURCED:
            parts.append(
                f"{item.field}{where}: this id was not returned by a tool in this turn, is not in session_state and "
                f"was not typed by the user. Look up the {item.expected} record first and use the id returned; "
                "never invent ids",
            )
        else:
            parts.append(
                f"{item.field}{where}: expects {item.expected} ids but this value came from "
                f"{', '.join(item.seen)}. Get the {item.expected} id from a column or relation that points to "
                f"{item.expected}",
            )
    more = f" (+{len(violations) - 5} more)" if len(violations) > 5 else ""
    return "; ".join(parts) + more
