
"""RunState – object duy nhất đi xuyên qua các stage của một request."""

from typing import Literal

from pydantic import Field

from ..default import SystemModel, NonNegInt
from ..inbound import InboundRequest
from ..security.principal import PrincipalContext, RequestContext
from .agent import AgentRun
from .analysis import Analysis
from .catalog import CatalogMatch
from .facts import ChoiceOption
from .orchestration import ExecutionPlan
from .retrieval import Candidate, RetrievalTrace
from .run_context import RunContext
from .run_stats import RunStats
from .security import SecurityDecision



class RunState(SystemModel):
    input: InboundRequest
    principal: PrincipalContext                # auth dependency, không lấy từ body
    request_context: RequestContext
    context_input: RunContext | None = None   # ContextLoader output
    context: RunContext | None = None         # Prune output
    context_status: Literal["pending", "loaded", "pruned"] = "pending"
    analysis: Analysis | None = None           # Context stage
    plan: ExecutionPlan | None = None          # Execution stage
    retrieval_traces: list[RetrievalTrace] = Field(default_factory=list)  # Tool stage
    social_reply: Literal["capabilities", "identity", "thanks", "feedback", "greeting"] | None = Field(
        default=None, exclude=True)
    review_question: str | None = Field(default=None, exclude=True)
    review_lookup: str | None = Field(default=None, exclude=True)
    review_io_alias: str | None = Field(default=None, exclude=True)
    review_blocked: bool = Field(default=False, exclude=True)
    stats: RunStats = Field(default_factory=RunStats)
    iteration: NonNegInt = 0
    security: SecurityDecision | None = None
    agent: AgentRun | None = None              # chỉ có ở luồng agent (kênh CRM)
    # Nút đã bấm (`message.choice_ref`) sau khi service kiểm khớp lựa chọn đang chờ; None = xử lý như văn bản.
    chosen_option: ChoiceOption | None = None
    # Chỉ RunState con của tool tra cứu (luồng agent):
    # model đã được xác nhận trong lượt agent, guard nhận như bằng chứng;
    evidence_models: list[str] = Field(default_factory=list)
    # model tìm theo bảng capabilities (CatalogLookupStage).
    catalog_match: CatalogMatch | None = None

    # --- Source registry: suy ra từ trace, không lưu trùng ---------------
    def sources(self) -> dict[str, Candidate]:
        """source_id → candidate đã được chọn, qua mọi lần retrieval."""
        return {
            c.source_id: c
            for t in self.retrieval_traces
            for c in t.candidates
            if c.selected and c.source_id
        }

    def next_source_id(self) -> str:
        """Cấp ID S# mới, tiếp nối các S# đã dùng trong history và run hiện tại."""
        used = set(self.sources())
        if self.context:
            for m in self.context.conversation.history:
                used.update(c.source_id for c in m.citations)
        n = max((int(s[1:]) for s in used), default=0)
        return f"S{n + 1}"

    def add_trace(self, trace: RetrievalTrace) -> None:
        self.retrieval_traces = [*self.retrieval_traces, trace]
