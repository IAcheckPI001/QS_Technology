"""Contract của một tool agent: spec, context, kết quả invoke."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from typing import Any, ClassVar, Literal, TypeVar

from pydantic import BaseModel

from app.modules.chatbot.schemas.default import SystemModel
from app.modules.chatbot.schemas.system import AgentRun, RunState, ToolMemory, ToolTurnState
from app.modules.chatbot.stages.execution_stage import SourceAllocator
from app.util.json_text import to_json

# Mã lỗi khi call vượt trần riêng của tool trong lượt (runner áp `max_calls_per_turn`, tool có thể
# áp trần riêng khác); call này không trừ trần chung của lượt.
TOOL_CALL_LIMIT = "tool_call_limit"
TOOL_OUTPUT_TOO_LARGE = "tool_output_too_large"

# Biên an toàn (token) cho các trường truncated/omitted_sources tool thêm vào sau khi cắt output.
TRUNCATION_MARGIN_TOKENS = 32

# Tín hiệu tiến độ của một output thành công (Đợt 1 gói C): ok = có dữ liệu dùng được; empty = không
# có dữ liệu thỏa điều kiện; ambiguous = cần nhân viên chọn/làm rõ trước khi đi tiếp. Runner dùng
# tín hiệu này để dừng sớm, không cần biết tool làm gì.
Progress = Literal["ok", "empty", "ambiguous"]


class ToolRejected(Exception):
    """Tool từ chối call vì lý do nghiệp vụ, trước khi làm việc chính.

    Registry trả `code` và `detail` cho LLM để nó tự sửa call. `detail` do tool
    viết: chỉ nêu lý do, không chứa dữ liệu nhạy cảm.
    """

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class ToolArgumentError(ToolRejected):
    """Argument hợp lệ về schema nhưng sai về nghiệp vụ (vd. trích nguồn không tồn tại)."""

    def __init__(self, detail: str) -> None:
        super().__init__("tool_invalid_args", detail)


class ToolOutput(SystemModel):
    """Output có kiểu của tool; `to_llm` quyết định cách cắt khi vượt budget token."""

    size_hint: ClassVar[str | None] = None

    def for_turn(self, state: RunState) -> "ToolOutput":
        """Cập nhật metadata sau cả lô call song song hoặc khi dùng lại output."""
        return self

    def visible_output(self, payload: dict[str, Any]) -> "ToolOutput":
        """Dữ liệu dùng cho progress, bằng chứng và facts sau khi giới hạn kích thước."""
        return self

    def delivery_metrics(self, *, dropped: bool = False) -> dict[str, int]:
        return {}

    def fit(self, budget_tokens: int, count: Callable[[str], int], extra: dict[str, Any]) -> dict[str, Any]:
        reserve = count(to_json(extra)) if extra else 0
        return self.to_llm(budget_tokens - reserve, count)

    def to_llm(self, budget_tokens: int, count: Callable[[str], int]) -> dict[str, Any]:
        # Mặc định không cắt: registry trả tool_output_too_large nếu vượt budget.
        return self.model_dump(mode="json")


StateT = TypeVar("StateT", bound=ToolTurnState)


@dataclass(frozen=True)
class ToolContext:
    """Thứ tool được dùng từ lượt cha. Không cho tool ghi vào state cha ngoài các API này."""

    parent_state: RunState
    sources: SourceAllocator
    tool_call_id: str

    def turn_state(self, state_type: type[StateT]) -> StateT:
        """State riêng của tool trong lượt agent (tạo khi gọi lần đầu)."""
        if self.parent_state.agent is None:
            self.parent_state.agent = AgentRun()
        return self.parent_state.agent.ensure_tool_state(state_type)


ToolRun = Callable[[Any, ToolContext], Awaitable[ToolOutput]]
# (arguments_raw, detail lỗi, context): argument LLM gửi không qua được validate nên không
# tới `run`; tool muốn giám sát chất lượng argument (vd. audit của crm_query) thì gắn hook.
InvalidArgsHook = Callable[[str, str, ToolContext], None]


@dataclass(frozen=True)
class ToolSpec:
    """Mọi hành vi riêng của tool khai báo ở đây; orchestrator không biết tool làm gì.

    description: khi nào gọi và input (gửi qua tham số `tools` của provider).
    guide: cách đọc output và bước tiếp theo của riêng tool này; ghép vào system
    prompt chỉ khi principal được dùng tool, để luật của tool này không áp lên tool khác.
    """

    name: str
    description: str
    input_model: type[BaseModel]        # bắt buộc extra="forbid"
    output_model: type[ToolOutput]
    run: ToolRun
    guide: str = ""
    read_only: bool = True
    concurrency_safe: bool = True       # chỉ chạy song song khi mọi tool trong batch đều True
    # Call trùng (cùng argument) trong lượt dùng lại kết quả thành công trước đó.
    # None = theo read_only: tool ghi không bao giờ bị gộp/bỏ qua ngầm.
    deduplicate: bool | None = None
    max_calls_per_turn: int | None = None   # trần riêng, ngoài giới hạn chung của lượt
    timeout_s: float = 20.0
    required_scope: str | None = None   # chưa dùng: điểm gắn phân quyền theo role/scope
    on_invalid_args: InvalidArgsHook | None = None   # gọi khi argument không parse/validate được
    # Tin nhắn của người dùng mà tool này phải được gọi trước khi trả lời (vd nhắc mã model):
    # lượt trả lời không gọi tool nào thì runner chạy lại một bước, bắt buộc gọi tool.
    requires_call: Callable[[str], bool] | None = None
    # Theo state của lượt (không chỉ tin nhắn): tool này phải được gọi trước khi trả lời, kể cả khi
    # lượt đã gọi tool khác; runner xử lý như requires_call.
    requires_attempt: Callable[[RunState], bool] | None = None
    # Tín hiệu tiến độ của output thành công; None = mọi output thành công là "ok".
    progress: Callable[[Any], Progress] | None = None

    # Mã lỗi nghĩa là "argument sai, sửa được" (như ModelRetry của Pydantic AI): LLM trả lời ngay sau
    # lỗi này mà chưa gọi lại tool thì runner bắt sửa một lần (LC-4, 2026-11-20).
    repairable_errors: frozenset[str] = frozenset({"tool_invalid_args"})
    # Định danh output để lại cho phiên (Đợt 1 gói A, facts L2); None = tool không ghi gì.
    remember: Callable[[Any], ToolMemory | None] | None = None
    # Bằng chứng cho các call sau chỉ được lấy từ phần đã gửi cho model.
    on_visible: Callable[[RunState, str, Any], None] | None = None
    # Chỉ dẫn thêm cho LLM khi tool còn điều chưa giải quyết của lượt (vd định danh bị chặn mà chưa tra lại được):
    # runner chèn trước bước chốt, và nhắc một lần nếu LLM trả lời khi còn điều đó. None/"" = không có.
    final_note: Callable[[Any], str | None] | None = None
    # Chỉ dẫn riêng của lượt, nối vào system prompt trước bước LLM đầu. "" = không thêm.
    turn_guide: Callable[[RunState], str] | None = None
    # Câu hỏi chỉ cần trích dữ liệu đã xác minh trong phiên. None để chạy agent như thường.
    answer_from_context: Callable[[RunState], str | None] | None = None
    # Message system chèn sau lô call có kết quả ok của tool này. "" = không chèn.
    delivery_note: Callable[[RunState], str] | None = None
    # Hậu xử lý câu trả lời cuối; runner gọi với mọi tool được phép, kể cả tool không chạy trong lượt.
    compose_answer: Callable[[RunState, str], str] | None = None

    def progress_of(self, output: ToolOutput) -> Progress:
        return self.progress(output) if self.progress is not None else "ok"

    @property
    def deduplicates(self) -> bool:
        return self.read_only if self.deduplicate is None else self.deduplicate


@dataclass(frozen=True)
class ToolOutcome:
    """Kết quả của đúng một tool call; lỗi là mã, không phải exception."""

    tool_call_id: str
    name: str
    output: ToolOutput | None = None
    error_code: str | None = None
    error_detail: str | None = None
    latency_ms: int = 0

    @property
    def ok(self) -> bool:
        return self.error_code is None

    def message_content(
        self,
        budget_tokens: int,
        count: Callable[[str], int],
        extra: dict[str, Any] | None = None,
    ) -> str:
        """Nội dung message role=tool gửi lại cho LLM (xem `render_message`)."""
        return self.render_message(budget_tokens, count, extra).content

    def render_message(
        self,
        budget_tokens: int,
        count: Callable[[str], int],
        extra: dict[str, Any] | None = None,
    ) -> "ToolMessage":
        """Message role=tool kèm số đo cho trace (số token, có bị cắt không).

        extra: khoá runner thêm vào (vd ngân sách còn lại của lượt); phần token của nó được trừ
        khỏi budget trước khi tool cắt output, nên không làm output vượt budget.
        """
        extra = extra or {}
        if self.output is None:
            text = _error_text(self.error_code, self.error_detail, extra, budget_tokens, count)
            return ToolMessage(text, count(text))
        payload = self.output.fit(budget_tokens, count, extra)
        text = to_json({**payload, **extra})
        tokens = count(text)
        if tokens > budget_tokens or payload.get("error") == TOOL_OUTPUT_TOO_LARGE:
            text = _error_text(TOOL_OUTPUT_TOO_LARGE, self.output.size_hint, extra, budget_tokens, count)
            return ToolMessage(text, count(text), truncated=True, too_large=True,
                               metrics=self.output.delivery_metrics(dropped=True))
        visible = self.output.visible_output(payload)
        return ToolMessage(text, tokens, truncated=payload.get("truncated") is True,
                           visible=visible, metrics=visible.delivery_metrics())

    def delivered(self, message: "ToolMessage") -> "ToolOutcome":
        if message.too_large:
            return replace(self, output=None, error_code=TOOL_OUTPUT_TOO_LARGE)
        return replace(self, output=message.visible)


def _error_text(
    code: str | None, detail: str | None, extra: dict[str, Any], budget_tokens: int, count: Callable[[str], int],
) -> str:
    """Bỏ dần detail rồi extra cho tới khi vừa budget; mã lỗi luôn còn."""
    candidates = [{"error": code, **extra}, {"error": code}]
    if detail:
        candidates.insert(0, {"error": code, "detail": detail, **extra})
    for payload in candidates[:-1]:
        text = to_json(payload)
        if count(text) <= budget_tokens:
            return text
    return to_json(candidates[-1])


@dataclass(frozen=True)
class ToolMessage:
    """Nội dung gửi LLM và số đo của nó (chỉ số, không có nội dung, để ghi trace)."""

    content: str
    tokens: int
    truncated: bool = False      # tool đã lược bớt output (dòng, nguồn) cho vừa budget
    too_large: bool = False      # lược rồi vẫn quá budget: LLM chỉ nhận tool_output_too_large
    visible: ToolOutput | None = field(default=None, repr=False)
    metrics: dict[str, int] = field(default_factory=dict)

    def trace_attributes(self) -> dict[str, object]:
        attributes: dict[str, object] = {"output_tokens": self.tokens, "truncated": self.truncated}
        if self.too_large:
            attributes["output_too_large"] = True
        attributes.update(self.metrics)
        return attributes


