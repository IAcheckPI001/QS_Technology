

"""Mô hình nội bộ pipeline – có thể sửa tự do, không ảnh hưởng hợp đồng với CRM."""
 
from .analysis import (
    Analysis,
    ClarificationPlan,
    Entity,
    ExtractedEntities,
    Intent,
    RetrievalBatch,
    RetrievalPlan,
    RetrievalTarget,
    Route,
    SubQueryClarification,
    SubQueryAnalysis,
)
from .retrieval import (
    Candidate,
    ChunkAsset,
    ChunkHit,
    ChunkMatch,
    ChunkRecord,
    RetrievalFilters,
    RetrievalParams,
    RetrievalQuery,
    RetrievalRequest,
    RetrievalResult,
    RetrievalSubQueryResult,
    RetrievalTrace,
    Scores,
)
from .run_context import (
    Conversation, ConversationMessage, HistoryCitation, ModelProvider,
    QueryInfo, RetrievalScope, RewriteInfo, RewriteMethod, RunContext, 
    MAX_LAST_MODELS,ConversationState, Mode, PendingClarification
)
from .facts import ChoiceOption, PendingChoice, SessionEntity, SessionFacts, SessionLookup, ToolMemory
from .agent import (
    AgentRun,
    AgentStep,
    AgentToolPlan,
    AssistantTurn,
    LLMCapabilities,
    SchemaDialect,
    TokenUsage,
    ToolCallRequest,
    ToolChoice,
    FinalReason,
    ToolTurnState,
)
from .catalog import CatalogConditions, CatalogMatch, CatalogModel, CatalogNextAction
from .run_state import RunState
from .run_stats import LLMCall, LLMStage, RunStats, TokenTotal, ChatRequest
from .security import SecurityAction, SecurityDecision, SecurityFinding, SecuritySeverity
from .orchestration import (
    ExecutionPlan,
    ExecutionTask,
    NormalizedTaskResult,
    TaskError,
    TaskKind,
    TaskStatus,
)
 
__all__ = [
    "Analysis", "ClarificationPlan", "Entity", "ExtractedEntities", "Intent", "RetrievalBatch",
    "RetrievalPlan", "RetrievalTarget", "Route", "SubQueryClarification", "SubQueryAnalysis",
    "Candidate", "ChunkAsset", "ChunkHit", "ChunkMatch", "ChunkRecord", "RetrievalFilters", "RetrievalParams", "RetrievalQuery",
    "RetrievalRequest", "RetrievalResult", "RetrievalSubQueryResult",
    "RetrievalTrace", "Scores",
    "Conversation", "ConversationMessage", "ConversationState", "Mode", "PendingClarification",
    "HistoryCitation", "ModelProvider",
    "QueryInfo", "RetrievalScope", "RewriteInfo", "RewriteMethod", "RunContext",
    "RunState", "LLMCall", "LLMStage", "RunStats", "TokenTotal", "ChatRequest",
    "SecurityAction", "SecurityDecision", "SecurityFinding", "SecuritySeverity",
    "ExecutionPlan", "ExecutionTask", "NormalizedTaskResult", "TaskError",
    "TaskKind", "TaskStatus",
    "AgentRun", "AgentStep", "AgentToolPlan", "AssistantTurn", "LLMCapabilities",
    "SchemaDialect", "TokenUsage", "ToolCallRequest", "ToolChoice", "ToolTurnState", "FinalReason",
    "ChoiceOption", "PendingChoice", "SessionEntity", "SessionFacts", "SessionLookup", "ToolMemory",
    "CatalogConditions", "CatalogMatch", "CatalogModel", "CatalogNextAction",
]
 