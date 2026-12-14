"""Hợp đồng của luồng agent: capability provider, tool-call protocol và trace từng bước."""

from typing import Any, Literal, TypeVar

from pydantic import Field

from ..default import NonEmptyStr, NonNegInt, SystemModel
from .facts import CrmPage, ToolMemory
from .orchestration import ExecutionPlan

# json_schema_full: JSON Schema thường, cho phép union (anyOf); dùng cho provider nhận tool không strict (Claude).
SchemaDialect = Literal["openai_strict", "json_schema_basic", "json_schema_full"]
ToolChoice = Literal["auto", "none", "required"]
# Lý do lượt agent kết thúc (Đợt 1 gói C): answered = LLM tự trả lời; limit = hết bước, lượt gọi
# tool hoặc thời gian; plateau = tool rỗng/lỗi hai bước liên tiếp; ambiguous = tool báo mơ hồ;
# budget = đã dùng nửa lượt gọi mà chưa có kết quả, hoặc vượt trần token vào của lượt;
# no_answer = LLM trả nội dung rỗng.
FinalReason = Literal["answered", "limit", "plateau", "ambiguous", "budget", "no_answer"]


class LLMCapabilities(SystemModel):
    """Khả năng tool-calling do implementation provider tự khai báo (không dò lúc chạy).

    Không giả định mọi endpoint OpenAI-compatible đều hỗ trợ đủ: agent chỉ được
    bật khi provider khai báo `tool_calling` và `tool_choice_none`.
    """

    tool_calling: bool = False
    parallel_tool_calls: bool = False
    tool_choice_none: bool = False
    schema_dialect: SchemaDialect = "json_schema_basic"
    # Model suy luận: token suy nghĩ tính vào giới hạn đầu ra (cần AGENT_MAX_COMPLETION_TOKENS lớn hơn).
    reasoning: bool = False


class ToolCallRequest(SystemModel):
    id: NonEmptyStr
    name: str
    # Chuỗi JSON nguyên bản của provider; registry mới parse và validate.
    arguments_raw: str


class TokenUsage(SystemModel):
    input_tokens: NonNegInt = 0
    output_tokens: NonNegInt = 0
    cached_input_tokens: NonNegInt | None = None   # phần input OpenAI lấy từ prompt cache
    reasoning_tokens: NonNegInt | None = None     # đã nằm trong output_tokens


class AssistantTurn(SystemModel):
    """Một response của provider: câu trả lời, các tool call, hoặc cả hai."""

    content: str | None = None
    tool_calls: list[ToolCallRequest] = Field(default_factory=list)
    finish_reason: str | None = None
    usage: TokenUsage = Field(default_factory=TokenUsage)
    # Chỉ truyền lại cho provider trong vòng lặp của lượt, không serialize vào history hoặc trace.
    continuation: list[dict[str, Any]] | None = Field(default=None, exclude=True, repr=False)


class AgentStep(SystemModel):
    """Một lần gọi LLM hoặc một tool call của lượt agent (không chứa nội dung)."""

    step: NonNegInt
    kind: Literal["llm", "tool"]
    name: str | None = None              # tên tool, hoặc tool_choice của lần gọi LLM
    tool_call_id: str | None = None
    # "ok", "deduplicated" (dùng lại kết quả call trùng trước đó) hoặc mã lỗi (tool_timeout, ...)
    status: NonEmptyStr
    latency_ms: NonNegInt = 0
    finish_reason: str | None = None


class AgentToolPlan(SystemModel):
    """Plan retrieval đã chạy bên trong một tool call (dùng cho retrieval snapshot)."""

    tool_call_id: NonEmptyStr
    question: NonEmptyStr
    plan: ExecutionPlan
    # Model của các sub-query đã trả lời được bằng nguồn (cập nhật ngữ cảnh model của phiên).
    product_models: list[NonEmptyStr] = Field(default_factory=list)


class ToolTurnState(SystemModel):
    """Base cho state riêng của một tool trong một lượt agent.

    Mỗi tool tự định nghĩa subclass (vd. model đã xác nhận của tool tài liệu);
    orchestrator không đọc nội dung, nên thêm tool không phải sửa AgentRun.
    """


StateT = TypeVar("StateT", bound=ToolTurnState)


class AgentRun(SystemModel):
    """State chung của một lượt agent, không thuộc riêng tool nào."""

    steps: list[AgentStep] = Field(default_factory=list)
    # S# -> nội dung nguồn mọi tool đã trả cho agent trong lượt (kiểm tra citation).
    source_texts: dict[str, str] = Field(default_factory=dict)
    # Nguồn của tool có thể bị lược khi render: chỉ được trích nếu đã có trong source_texts.
    budgeted_source_ids: set[str] = Field(default_factory=set)
    # [S#] trong câu trả lời cuối không phải nguồn của lượt: đã bị bỏ khỏi câu trả lời.
    invalid_citations: list[NonEmptyStr] = Field(default_factory=list)
    # State riêng theo tool, khóa là tên class state (mỗi class thuộc một tool).
    tool_states: dict[str, ToolTurnState] = Field(default_factory=dict)
    final_reason: FinalReason | None = None
    # Phần output tool để lại cho phiên (facts), theo thứ tự call; state_update gộp vào ConversationState.
    memory: list[ToolMemory] = Field(default_factory=list)
    next_page: CrmPage | None = Field(default=None, exclude=True)

    def add_step(self, step: AgentStep) -> None:
        self.steps = [*self.steps, step]

    def add_source_texts(self, texts: dict[str, str]) -> None:
        self.source_texts = {**self.source_texts, **texts}

    def tool_state(self, state_type: type[StateT]) -> StateT | None:
        state = self.tool_states.get(state_type.__name__)
        return state if isinstance(state, state_type) else None

    def ensure_tool_state(self, state_type: type[StateT]) -> StateT:
        state = self.tool_state(state_type)
        if state is None:
            state = state_type()
            self.tool_states[state_type.__name__] = state
        return state

    @property
    def answered_without_tools(self) -> bool:
        return not any(step.kind == "tool" for step in self.steps)
