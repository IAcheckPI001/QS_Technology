"""Trạng thái phiên có cấu trúc của luồng agent (Đợt 1 gói A, lớp L2).

Chỉ code ghi, từ output tool (không từ câu trả lời của LLM). Chỉ chứa định danh và nhãn ngắn:
id, mã, username, họ tên hoặc tiêu đề (≤ 80 ký tự). Không chứa số liệu, trạng thái, nội dung tin
nhắn, SĐT, email khách, địa chỉ, ghi chú: số liệu luôn phải tra lại. Lưu trong
`chat_history.conversation_state.facts` (ảnh chụp mỗi lượt). `pending_choice` (LC-20) giữ các lựa chọn
của câu hỏi lại cùng loại dữ liệu đó (nhãn và mã/username/id).
"""

from typing import Literal

from pydantic import AwareDatetime, Field

from ..default import SystemModel

EntityKind = Literal["person", "customer", "model", "record"]

MAX_LABEL_CHARS = 80
MAX_ENTITIES = 20            # tổng thực thể giữ trong phiên
MAX_LOOKUPS = 5              # số lần tra gần nhất giữ lại
MAX_LIST_ROWS = 10           # mỗi danh sách chỉ ghi chừng này dòng đầu (có ordinal)
FACT_TTL_TURNS = 10          # mục không được nhắc lại sau chừng này lượt thì bị bỏ
MAX_CHOICE_OPTIONS = 6       # LC-20: số lựa chọn tối đa giữ cho câu hỏi lại
MAX_CHOICE_ASKS = 2          # LC-20 C: hỏi lại cùng một tập lựa chọn tới chừng này lần thì thôi hỏi


def clip(text: str, limit: int = MAX_LABEL_CHARS) -> str:
    """Một dòng, cắt độ dài: nhãn là dữ liệu hiển thị, không mang xuống dòng hay chỉ dẫn dài."""
    flat = " ".join(str(text).split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


class SessionEntity(SystemModel):
    kind: EntityKind
    table: str | None = None               # bảng CRM nguồn; None với model sản phẩm
    id: str | None = None                  # UUID nguyên văn từ tool
    keys: dict[str, str] = Field(default_factory=dict)   # username, code
    label: str = ""
    ordinal: int | None = None             # vị trí trong danh sách gần nhất (1 = dòng đầu)
    source_tool: str
    turn: int = 0                          # lượt gần nhất thực thể được tool trả lại

    def same_as(self, other: "SessionEntity") -> bool:
        if self.table != other.table or self.kind != other.kind:
            return False
        if self.id and other.id:
            return self.id == other.id
        shared = set(self.keys) & set(other.keys)
        if shared:
            return all(self.keys[key] == other.keys[key] for key in shared)
        return not self.id and not other.id and self.label == other.label


class SessionLookup(SystemModel):
    tool: str
    summary: str                           # code dựng: bảng, cột lọc (không giá trị), tổng
    total: int | None = None
    turn: int = 0


class ChoiceOption(SystemModel):
    n: int                                 # số thứ tự hiển thị (1 = đầu)
    label: str                             # tên hiển thị (≤ 80 ký tự)
    key: str                               # giá trị gọi lại tool: mã model, username hoặc id


class PendingChoice(SystemModel):
    """LC-20: các lựa chọn của câu hỏi lại đang chờ nhân viên chọn. Chỉ code ghi, từ output tool `ambiguous`."""

    kind: Literal["model", "person"]
    source_tool: str
    options: list[ChoiceOption] = Field(min_length=1, max_length=MAX_CHOICE_OPTIONS)
    asked_turn: int = 0                    # lượt (SessionFacts.turn) hỏi gần nhất
    attempts: int = 1                      # số lượt liên tiếp đã hỏi lại cùng tập lựa chọn
    asked_history_id: str | None = None    # history_id của lượt hỏi = `choice_id` của event `choice`

    def same_options(self, other: "PendingChoice") -> bool:
        return self.kind == other.kind and {item.key for item in self.options} == {item.key for item in other.options}


class ToolMemory(SystemModel):
    """Phần một output tool để lại cho phiên (tool tự trích bằng hàm thuần)."""

    entities: list[SessionEntity] = Field(default_factory=list)
    lookup: SessionLookup | None = None
    is_list: bool = False                  # output là danh sách có thứ tự (ordinal hợp lệ)
    choice: PendingChoice | None = None    # output cần nhân viên chọn (asked_turn/attempts do merge_facts đặt)


class CrmPage(SystemModel):
    """Chỉ metadata của bảng đã trình bày. Không lưu filter, credential hoặc dòng CRM."""

    version: Literal[1] = 1
    history_id: str
    started_at: AwareDatetime
    dataset: str = Field(pattern=r"^[a-z_][a-z0-9_]*$")
    columns: list[str] = Field(min_length=1, max_length=12)
    order: list[str] = Field(max_length=3)
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")
    offset: int = Field(ge=0, le=1000)
    displayed_rows: int = Field(ge=1, le=50)
    page_size: int = Field(ge=1, le=50)
    target: int | None = Field(default=None, gt=0)
    total: int | None = Field(default=None, ge=0)
    next_offset: int | None = Field(default=None, ge=1, le=1000)
    status: Literal["ready", "end", "unsafe_order", "offset_limit"]
    table_digest: str = Field(default="", pattern="^[a-f0-9]{64}$")
    signature: str = Field(default="", pattern="^[a-f0-9]{64}$")


class SessionFacts(SystemModel):
    turn: int = 0                          # số lượt agent đã ghi facts
    owner: str | None = None               # acting_user_id của phiên khi ghi; đổi người thì xoá
    entities: list[SessionEntity] = Field(default_factory=list, max_length=MAX_ENTITIES)
    lookups: list[SessionLookup] = Field(default_factory=list, max_length=MAX_LOOKUPS)
    # Lượt trước kết thúc bằng câu hỏi làm rõ hoặc dừng sớm (final_reason của lượt đó).
    pending_reason: str | None = None
    # Lượt trước hỏi lại kèm lựa chọn (chỉ sống một lượt: lượt sau không hỏi lại thì xoá).
    pending_choice: PendingChoice | None = None


def turn_choice(memory: list[ToolMemory]) -> PendingChoice | None:
    """Lựa chọn của câu hỏi lại trong lượt: của output `ambiguous` cuối cùng (theo thứ tự call)."""
    return next((item.choice for item in reversed(memory) if item.choice is not None), None)
