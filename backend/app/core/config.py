import json
import math
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import AwareDatetime, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.pricing import ModelPrice, parse_price_overrides


DEFAULT_CRM_AGENT_ID = "76a12432-5b85-4cc4-ae14-54f085cf4f67"


def _env_file() -> Path | None:
    """`.env` của backend; `APP_ENV_FILE=""` (test) tắt việc đọc file để kết quả không phụ thuộc máy."""
    override = os.environ.get("APP_ENV_FILE")
    if override is None:
        return Path(__file__).resolve().parents[2] / ".env"
    return Path(override) if override else None


def _parse_origins(value: str | list[str]) -> list[str]:
    origins = value.split(",") if isinstance(value, str) else value
    return [origin.strip().rstrip("/") for origin in origins if origin.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file(),
        env_file_encoding="utf-8",
        enable_decoding=False,
        extra="ignore",
    )
    embedding_model: str = Field(default="text-embedding-3-small", alias="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(default=1536, alias="EMBEDDING_DIMENSIONS")
    # Tham số retrieval khởi đầu để thử nghiệm, chưa tối ưu cho dữ liệu QS Technology:
    # điều chỉnh theo Recall@k, số parent trùng và độ dài context thực tế.
    retrieval_vector_candidate_k: int = Field(default=20, alias="RETRIEVAL_VECTOR_CANDIDATE_K")
    retrieval_fts_candidate_k: int = Field(default=20, alias="RETRIEVAL_FTS_CANDIDATE_K")
    retrieval_rrf_k: int = Field(default=60, alias="RETRIEVAL_RRF_K")
    retrieval_final_chunk_top_k: int = Field(default=6, alias="RETRIEVAL_FINAL_CHUNK_TOP_K")
    retrieval_max_context_parents: int = Field(default=5, alias="RETRIEVAL_MAX_CONTEXT_PARENTS")
    # Cosine similarity tối thiểu để chunk được coi là liên quan; cần đo lại trên dữ liệu thật.
    retrieval_min_similarity: float = Field(default=0.25, alias="RETRIEVAL_MIN_SIMILARITY")
    retrieval_spec_boost: float = Field(default=0.005, alias="RETRIEVAL_SPEC_BOOST")
    # So sánh nhiều model (Đợt 1 gói E, 2026-11-20): số chunk riêng của mỗi model, và số chunk chung
    # (khớp nhiều model, vd bảng chọn model) giữ thêm.
    # Mặc định 2 + 4 là quyết định TẠM (2026-11-20), kiểm lại trên bộ câu so sánh trong LOG crm-agent.
    retrieval_compare_per_model: int = Field(default=2, ge=1, alias="RETRIEVAL_COMPARE_PER_MODEL")
    retrieval_compare_shared: int = Field(default=4, ge=0, alias="RETRIEVAL_COMPARE_SHARED")
    # D-009: chat chỉ đọc chunk `review_status = 'approved'` của doc_chunks_v2. Dev/staging đặt false để thử với
    # chunk `draft`; production giữ true (chưa có chunk approved thì chat không tìm thấy tài liệu nào).
    retrieval_approved_only: bool = Field(default=True, alias="RETRIEVAL_APPROVED_ONLY")
    # D-014 giai đoạn B: event SSE `sources` (nguồn đã trích dẫn kèm ảnh) và URL ký cho ảnh trong bucket private.
    # Mặc định tắt (TR-16); bật cần SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY (chỉ ở backend, không gửi cho client).
    chat_sources_enabled: bool = Field(default=False, alias="CHAT_SOURCES_ENABLED")
    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_service_role_key: str = Field(default="", alias="SUPABASE_SERVICE_ROLE_KEY", repr=False)
    asset_url_ttl_s: int = Field(default=900, ge=60, le=3600, alias="ASSET_URL_TTL_S")
    # WU-17 đợt 3A: event SSE `status` (bước xử lý, chỉ mã + số đếm) cho dòng hoạt động AI của widget.
    chat_status_events_enabled: bool = Field(default=False, alias="CHAT_STATUS_EVENTS_ENABLED")
    # Event SSE `choice` (nút chọn khi bot hỏi lại) và trường gửi lên `message.choice_ref`, chung mọi kênh
    # (thiết kế docs/ai/reports/chat_choice_event_design_2026-12-04.md). Tắt: bỏ qua choice_ref, không gửi event.
    chat_choice_events_enabled: bool = Field(default=False, alias="CHAT_CHOICE_EVENTS_ENABLED")
    source_images_max: int = Field(default=3, ge=0, le=10, alias="SOURCE_IMAGES_MAX")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    # Provider chung của OPENAI_MODEL: luồng website (phân tích, trả lời), stage phân tích trong product_docs_ask,
    # và vòng lặp agent khi AGENT_MODEL trống. Effort chỉ áp cho model suy luận (gpt-5…, gpt-6-luna); rỗng = mặc
    # định của provider. Luna với effort khác none cần OPENAI_API=responses.
    openai_reasoning_effort: str = Field(default="", alias="OPENAI_REASONING_EFFORT")
    openai_api: Literal["chat_completions", "responses"] = Field(default="chat_completions", alias="OPENAI_API")
    usd_to_vnd_rate: float = Field(default=26000, alias="USD_TO_VND_RATE")
    # Ghi đè bảng giá model (USD / 1 triệu token) dùng để tính chi phí thật của lượt (B3,
    # core/pricing.py), dạng JSON {"model": {"input": .., "cached_input": .., "output": ..}}.
    llm_prices_json: str = Field(default="", alias="LLM_PRICES_JSON")
    
    context_token_budget: int = Field(default=2048, alias="CONTEXT_TOKEN_BUDGET",)
    # Kênh CRM chạy luồng agent (tool-calling); "pipeline" để rollback về luồng tra cứu cũ.
    crm_chat_flow: Literal["agent", "pipeline"] = Field(default="agent", alias="CRM_CHAT_FLOW")
    # Giới hạn của một lượt agent. Mọi timeout lấy từ deadline chung AGENT_TURN_TIMEOUT_S;
    # AGENT_FINAL_RESERVE_S được giữ lại cho bước trả lời cuối.
    # 6: một câu hỏi CRM thường cần crm_schema → crm_query → (sửa query) → trả lời.
    agent_max_steps: int = Field(default=6, alias="AGENT_MAX_STEPS")
    agent_max_tool_calls: int = Field(default=8, alias="AGENT_MAX_TOOL_CALLS")
    agent_turn_timeout_s: float = Field(default=60.0, alias="AGENT_TURN_TIMEOUT_S")
    agent_llm_timeout_s: float = Field(default=20.0, alias="AGENT_LLM_TIMEOUT_S")
    agent_tool_timeout_s: float = Field(default=20.0, alias="AGENT_TOOL_TIMEOUT_S")
    agent_final_reserve_s: float = Field(default=10.0, alias="AGENT_FINAL_RESERVE_S")
    agent_tool_output_tokens: int = Field(default=3000, alias="AGENT_TOOL_OUTPUT_TOKENS")
    agent_parallel_tools: int = Field(default=3, alias="AGENT_PARALLEL_TOOLS")
    agent_max_concurrent_runs: int = Field(default=8, alias="AGENT_MAX_CONCURRENT_RUNS")
    # Số lượt (hỏi + đáp) gần nhất vòng lặp agent đưa vào prompt; 0 = không đưa lịch sử.
    agent_history_turns: int = Field(default=3, ge=0, alias="AGENT_HISTORY_TURNS")
    # Số lượt hoàn tất gần nhất ContextLoader đọc từ DB (dùng chung website và CRM); trước đây đọc cả phiên.
    context_history_turns: int = Field(default=10, ge=1, alias="CONTEXT_HISTORY_TURNS")
    # Trần token vào cộng dồn của các bước LLM trong vòng lặp agent (Đợt 1 gói C): vượt thì dừng gọi
    # tool, chuyển sang bước chốt. 0 = tắt. 40k (2026-11-20, LC-7): một lượt CRM 3 bước đã ~20k (mỗi bước ~6-8k).
    agent_turn_input_budget: int = Field(default=40000, ge=0, alias="AGENT_TURN_INPUT_BUDGET")
    # Model riêng cho vòng lặp agent (kênh CRM); rỗng = OPENAI_MODEL. Stage phân tích trong tool
    # product_docs_ask và luồng website vẫn dùng OPENAI_MODEL.
    agent_model: str = Field(default="", alias="AGENT_MODEL")
    # Nhà cung cấp của vòng lặp agent. "anthropic" cần ANTHROPIC_API_KEY và AGENT_MODEL là model Claude
    # (vd claude-sonnet-5-5); AGENT_REASONING_EFFORT khi đó thành `output_config.effort` (low/medium/high)
    # và AGENT_MAX_COMPLETION_TOKENS nên từ 4000 (thinking tính vào trần đầu ra).
    agent_provider: Literal["openai", "anthropic"] = Field(default="openai", alias="AGENT_PROVIDER")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    agent_openai_api: Literal["chat_completions", "responses"] = Field(
        default="chat_completions", alias="AGENT_OPENAI_API",
    )
    # Chỉ áp dụng cho model suy luận (gpt-5…, o3…): none/minimal/low/medium/high (tuỳ model).
    agent_reasoning_effort: str = Field(default="", alias="AGENT_REASONING_EFFORT")
    # Giới hạn token đầu ra mỗi bước LLM của agent; model suy luận tính cả token suy nghĩ
    # nên cần lớn hơn (khoảng 4000).
    agent_max_completion_tokens: int = Field(default=1200, alias="AGENT_MAX_COMPLETION_TOKENS")
    # Tool CRM (thử nghiệm): crm_schema + crm_query gọi Reporting API của CRM bằng
    # Bearer <crm_access_token | acting_user_id>. CRM_TOOLS và catalog crm_report/crm_records
    # (phương án A) đã bỏ 2026-11-16 (D-010); biến CRM_TOOLS còn sót trong .env bị bỏ qua.
    crm_report_enabled: bool = Field(default=False, alias="CRM_REPORT_ENABLED")
    crm_schema_cache_s: float = Field(default=600.0, alias="CRM_SCHEMA_CACHE_S")
    # Audit crm_query có cả giá trị filter và body gửi CRM (có thể là PII) vào logger
    # app.crm_query.audit. Chỉ bật có thời hạn để đánh giá chất lượng query.
    crm_query_audit_log: bool = Field(default=False, alias="CRM_QUERY_AUDIT_LOG")
    # File JSONL của audit (chỉ khi CRM_QUERY_AUDIT_LOG bật); đường dẫn tương đối tính từ gốc repo; rỗng = chỉ ra console.
    crm_query_audit_file: str = Field(default="data/crm_audit/query_audit.jsonl", alias="CRM_QUERY_AUDIT_FILE")
    crm_api_base_url: str = Field(default="", alias="CRM_API_BASE_URL")
    # P4: kiểm nguồn gốc và loại định danh trong filter crm_query. off = không kiểm; log = ghi vào audit/trace, không
    # chặn (đo dương tính giả); enforce = chặn (crm_identifier_unverified). Chưa bật enforce mặc định (Toma, 2026-11-28).
    crm_identifier_guard: Literal["off", "log", "enforce"] = Field(default="log", alias="CRM_IDENTIFIER_GUARD")
    crm_pagination_guard: Literal["off", "log", "enforce"] = Field(default="off", alias="CRM_PAGINATION_GUARD")
    crm_pagination_ttl_s: int = Field(default=600, ge=1, le=86400, alias="CRM_PAGINATION_TTL_S")
    crm_deterministic_tables: bool = Field(default=False, alias="CRM_DETERMINISTIC_TABLES")
    # Link mở trang CRM (reporting/raw/links.py): LLM viết crm:<bảng>/<id>, backend dựng đường dẫn tương đối sau P4.
    crm_deep_links_enabled: bool = Field(default=False, alias="CRM_DEEP_LINKS_ENABLED")
    # Origin ERP ghép trước đường dẫn (vd https://erp.qstcnc.com); rỗng = đường dẫn tương đối.
    crm_web_base_url: str = Field(default="", alias="CRM_WEB_BASE_URL")

    @field_validator("crm_web_base_url")
    @classmethod
    def _crm_web_origin(cls, value: str) -> str:
        """Chỉ nhận origin HTTPS (hoặc http://localhost), không có đường dẫn, query hay dấu / cuối."""
        value = value.strip()
        if not value:
            return ""
        parsed = urlsplit(value)
        local = parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1")
        if (parsed.scheme != "https" and not local) or not parsed.hostname or parsed.path or parsed.query \
                or parsed.fragment or parsed.username or parsed.password:
            raise ValueError("CRM_WEB_BASE_URL must be an origin such as https://erp.qstcnc.com")
        return f"{parsed.scheme}://{parsed.netloc}"
    crm_api_timeout_s: float = Field(default=10.0, alias="CRM_API_TIMEOUT_S")
    crm_report_timezone: str = Field(default="Asia/Ho_Chi_Minh", alias="CRM_REPORT_TIMEZONE")
    # Lease chống hai lượt chạy song song trên cùng phiên; hết hạn tự giải phóng nếu tiến trình chết.
    chat_turn_lease_s: int = Field(default=120, alias="CHAT_TURN_LEASE_S")
    # Trace từng lượt chat (app/core/tracing.py). Luôn thu thập và log tóm tắt; chỉ ghi
    # vào public.chat_traces khi bật (cần áp backend/sql/chat_traces.sql trước).
    chat_trace_persist: bool = Field(default=False, alias="CHAT_TRACE_PERSIST")
    chat_tokenizer_warmup: bool = Field(default=False, alias="CHAT_TOKENIZER_WARMUP")
    chat_analysis_fast_path_enabled: bool = Field(default=False, alias="CHAT_ANALYSIS_FAST_PATH_ENABLED")
    chat_trace_max_spans: int = Field(default=500, ge=10, alias="CHAT_TRACE_MAX_SPANS")
    ollama_base_url: str = Field(default="", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="", alias="OLLAMA_MODEL")
    ollama_timeout_seconds: float = Field(default=180.0, alias="OLLAMA_TIMEOUT_SECONDS")
    ollama_num_ctx: int = Field(default=8192, alias="OLLAMA_NUM_CTX")
    ollama_window_tokens: int = Field(default=2500, alias="OLLAMA_WINDOW_TOKENS")
    # Endpoint học tri thức chưa có xác thực: chỉ bật khi kiểm thử nội bộ.
    learning_api_enabled: bool = Field(default=False, alias="LEARNING_API_ENABLED")
    crm_review_enabled: bool = Field(default=False, alias="CRM_REVIEW_ENABLED")
    crm_review_drafts_enabled: bool = Field(default=False, alias="CRM_REVIEW_DRAFTS_ENABLED")
    crm_review_semantic_key_enabled: bool = Field(default=False, alias="CRM_REVIEW_SEMANTIC_KEY_ENABLED")
    crm_review_paraphrase_enabled: bool = Field(default=False, alias="CRM_REVIEW_PARAPHRASE_ENABLED")
    crm_review_preserve_query_enabled: bool = Field(default=False, alias="CRM_REVIEW_PRESERVE_QUERY_ENABLED")
    crm_review_conditions_enabled: bool = Field(default=False, alias="CRM_REVIEW_CONDITIONS_ENABLED")
    crm_lab_style: bool = Field(default=False, alias="CRM_LAB_STYLE")
    crm_lab_social: bool = Field(default=False, alias="CRM_LAB_SOCIAL")
    crm_lab_independent: bool = Field(default=False, alias="CRM_LAB_INDEPENDENT")
    crm_dev_scope_tester: str = Field(default="", alias="CRM_DEV_SCOPE_TESTER")
    crm_dev_scope_enabled: bool = Field(default=False, alias="CRM_DEV_SCOPE_ENABLED")
    crm_dev_followup_enabled: bool = Field(default=False, alias="CRM_DEV_FOLLOWUP_ENABLED")
    crm_dev_c2_tester: str = Field(default="", alias="CRM_DEV_C2_TESTER")
    crm_review_io_alias_enabled: bool = Field(default=False, alias="CRM_REVIEW_IO_ALIAS_ENABLED")
    retrieval_section_rank_enabled: bool = Field(default=False, alias="RETRIEVAL_SECTION_RANK_ENABLED")
    retrieval_comparison_focus_enabled: bool = Field(default=False, alias="RETRIEVAL_COMPARISON_FOCUS_ENABLED")
    crm_review_evidence_lab: bool = Field(default=False, alias="CRM_REVIEW_EVIDENCE_LAB")
    crm_comparison_context_lab: bool = Field(default=False, alias="CRM_COMPARISON_CONTEXT_LAB")
    crm_review_comparison_exact_enabled: bool = Field(default=False, alias="CRM_REVIEW_COMPARISON_EXACT_ENABLED")
    retrieval_evidence_enabled: bool = Field(default=False, alias="RETRIEVAL_EVIDENCE_ENABLED")
    # Câu liệt kê/đếm danh mục (lookup.product_catalog, không model, không điều kiện): tra theo từng dòng
    # trong coverage catalog thay cho top-k chung, để câu trả lời thấy đủ các dòng (kiểm CRM DEV 2026-12-18).
    retrieval_catalog_listing_enabled: bool = Field(default=False, alias="RETRIEVAL_CATALOG_LISTING_ENABLED")
    crm_widget_user_id_only: bool = Field(default=False, alias="CRM_WIDGET_USER_ID_ONLY")
    crm_widget_agent_ids: frozenset[str] = Field(default_factory=frozenset, alias="CRM_WIDGET_AGENT_IDS")

    crm_dev_extra_agent_ids: frozenset[str] = Field(default_factory=frozenset, alias="CRM_DEV_EXTRA_AGENT_IDS")

    @field_validator("crm_widget_agent_ids", "crm_dev_extra_agent_ids", mode="before")
    @classmethod
    def parse_widget_agents(cls, value):
        ids = json.loads(value) if isinstance(value, str) else value
        if not isinstance(ids, (list, set, frozenset)) or any(
            not isinstance(uid, str) or not uid or uid != uid.strip() or len(uid) > 128 for uid in ids
        ):
            raise ValueError("CRM widget agent list must be an array of CRM IDs")
        return ids

    # Tenant có mặt trong map dùng hàng chờ của widget thay cho callback bên CRM.
    crm_review_experts: dict[str, frozenset[str]] = Field(
        default_factory=lambda: {
            "qs_technology": frozenset({DEFAULT_CRM_AGENT_ID}),
        },
        alias="CRM_REVIEW_EXPERTS",
    )

    @field_validator("crm_review_experts", mode="before")
    @classmethod
    def parse_review_experts(cls, value):
        groups = json.loads(value) if isinstance(value, str) else value
        if not isinstance(groups, dict) or any(
            not isinstance(tenant, str) or not tenant.strip() or tenant != tenant.strip()
            or not isinstance(ids, (list, set, frozenset))
            or any(not isinstance(uid, str) or not uid.strip() or uid != uid.strip() or len(uid) > 128 for uid in ids)
            for tenant, ids in groups.items()
        ):
            raise ValueError("CRM_REVIEW_EXPERTS must map tenant IDs to arrays of CRM user IDs")
        return groups
    # D-020: website dùng câu đã duyệt có nguồn public. Chỉ có tác dụng khi CRM_REVIEW_ENABLED cũng bật.
    crm_review_website_enabled: bool = Field(default=False, alias="CRM_REVIEW_WEBSITE_ENABLED")
    # Toma 2026-12-18: nới luồng nháp D-022 trên CRM DEV. Bộ kiểm nội dung nháp (draft_scope_changed,
    # draft_unverified) thành cảnh báo; lệch phiên bản (review_outdated) tự lấy bản mới nhất; nháp giữ 7 ngày.
    crm_review_draft_relaxed: bool = Field(default=False, alias="CRM_REVIEW_DRAFT_RELAXED")
    crm_review_similarity: float = Field(default=0.95, ge=0.0, le=1.0, alias="CRM_REVIEW_SIMILARITY")
    crm_review_url: str = Field(default="", alias="CRM_REVIEW_URL")
    crm_review_token: SecretStr = Field(default=SecretStr(""), alias="CRM_REVIEW_TOKEN")
    # B2: GET /chatbot/conversations/metrics và /chatbot/conversations/{id} (chưa có xác thực, TR-16).
    workspace_conversation_api_enabled: bool = Field(default=False, alias="WORKSPACE_CONVERSATION_API_ENABLED")
    crm_costs_report_after: dict[str, AwareDatetime] = Field(default_factory=dict, alias="CRM_COSTS_REPORT_AFTER")
    @field_validator("crm_costs_report_after", mode="before")
    @classmethod
    def parse_report_cutoffs(cls, value):
        return json.loads(value) if isinstance(value, str) else value

    crm_costs_include_qs_widget: bool = Field(default=False, alias="CRM_COSTS_INCLUDE_QS_WIDGET")
    crm_costs_api_enabled: bool = Field(default=False, alias="CRM_COSTS_API_ENABLED")
    # Lượt thử dùng chung tenant Workspace. Chỉ một tenant báo cáo được chỉ định mới đọc được.
    crm_costs_test_owner: str = Field(default="", alias="CRM_COSTS_TEST_OWNER", max_length=128)

    @model_validator(mode="after")
    def _cost_currency(self) -> "Settings":
        if self.crm_costs_api_enabled and not (math.isfinite(self.usd_to_vnd_rate) and self.usd_to_vnd_rate > 0):
            raise ValueError("CRM_COSTS_API_ENABLED requires a positive, finite USD_TO_VND_RATE")
        return self

    # B6 phần đọc (2026-11-26): /workspace/documents (cây tài liệu CRM, mục lục, đoạn, link PDF). Chưa xác thực → tắt.
    workspace_documents_api_enabled: bool = Field(default=False, alias="WORKSPACE_DOCUMENTS_API_ENABLED")
    # D-016 Quản lý luồng: POST /workspace/flow-tests/{website,crm} chạy lượt thử (origin='test') bằng đúng
    # ChatbotService của chat thật, chung tiến trình. Chưa có xác thực Workspace (B1) → chỉ bật ở môi trường kiểm thử.
    flow_test_enabled: bool = Field(default=False, alias="FLOW_TEST_ENABLED")
    flow_test_website_analysis_effort: Literal["baseline", "none", "low", "medium"] = Field(
        default="baseline", alias="FLOW_TEST_WEBSITE_ANALYSIS_EFFORT",
    )
    flow_test_website_answer_effort: Literal["baseline", "none", "low", "medium"] = Field(
        default="baseline", alias="FLOW_TEST_WEBSITE_ANSWER_EFFORT",
    )
    flow_test_website_answer_prompt: Literal["baseline", "v1"] = Field(
        default="baseline", alias="FLOW_TEST_WEBSITE_ANSWER_PROMPT",
    )
    # Lượt thử chạy cùng lúc trong một tiến trình (tổng) và của một người thử; vượt → 429 flow_test_busy.
    flow_test_max_concurrent: int = Field(default=2, ge=1, le=8, alias="FLOW_TEST_MAX_CONCURRENT")
    flow_test_max_per_tester: int = Field(default=1, ge=1, le=4, alias="FLOW_TEST_MAX_PER_TESTER")
    # Cây tài liệu công khai của CRM (không có "/" cuối) để xin link xem/tải PDF mới khi bấm; cache theo giây.
    crm_docs_tree_url: str = Field(
        default="https://erp.qstcnc.com/api/v1/public/company-docs/website-tree", alias="CRM_DOCS_TREE_URL")
    crm_docs_base_url: str = Field(default="https://erp.qstcnc.com", alias="CRM_DOCS_BASE_URL")
    # Widget mở tài liệu nguồn đúng trang qua GET /chat/docs/{doc_id}/view (key website). Cần crm_documents.
    chat_doc_links_enabled: bool = Field(default=False, alias="CHAT_DOC_LINKS_ENABLED")
    crm_docs_cache_s: float = Field(default=300.0, ge=0, le=3600, alias="CRM_DOCS_CACHE_S")
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        alias="CORS_ORIGINS",
    )
    CORS_ALLOW_CREDENTIALS: bool = Field(default=False, alias="CORS_ALLOW_CREDENTIALS")
    TRUST_PROXY_REQUEST_ID: bool = Field(default=False, alias="TRUST_PROXY_REQUEST_ID")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    database_url: str = Field(alias="DATABASE_URL")
    database_echo: bool = Field(default=False, alias="DATABASE_ECHO")
    database_pool_size: int = Field(default=5, alias="DATABASE_POOL_SIZE")
    database_max_overflow: int = Field(default=5, alias="DATABASE_MAX_OVERFLOW")
    database_pool_recycle: int = Field(default=1800, alias="DATABASE_POOL_RECYCLE")
    database_pool_mode: str = Field(default="session", alias="DATABASE_POOL_MODE")

    @field_validator(
        "openai_api_key", "openai_model", "ollama_base_url", "ollama_model", "agent_model",
        "agent_reasoning_effort", "anthropic_api_key", "openai_reasoning_effort", mode="before",
    )
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("ollama_timeout_seconds", "ollama_num_ctx", "ollama_window_tokens")
    @classmethod
    def _validate_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Ollama timeout, num_ctx and window tokens must be greater than zero")
        return value

    @model_validator(mode="after")
    def _window_fits_context(self) -> "Settings":
        if self.ollama_window_tokens >= self.ollama_num_ctx:
            raise ValueError("OLLAMA_WINDOW_TOKENS must be smaller than OLLAMA_NUM_CTX")
        return self

    @field_validator("context_token_budget")
    @classmethod
    def _validate_context_budget(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("CONTEXT_TOKEN_BUDGET must be greater than zero")
        return value

    @field_validator(
        "embedding_dimensions",
        "retrieval_vector_candidate_k",
        "retrieval_fts_candidate_k",
        "retrieval_rrf_k",
        "retrieval_final_chunk_top_k",
        "retrieval_max_context_parents",
    )
    @classmethod
    def _validate_retrieval_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Embedding and retrieval sizes must be greater than zero")
        return value

    @model_validator(mode="after")
    def _final_top_k_within_candidates(self) -> "Settings":
        if self.retrieval_final_chunk_top_k > self.retrieval_vector_candidate_k:
            raise ValueError(
                "RETRIEVAL_FINAL_CHUNK_TOP_K must not exceed RETRIEVAL_VECTOR_CANDIDATE_K"
            )
        return self

    @field_validator(
        "agent_max_steps",
        "agent_max_tool_calls",
        "agent_turn_timeout_s",
        "agent_llm_timeout_s",
        "agent_tool_timeout_s",
        "agent_tool_output_tokens",
        "agent_parallel_tools",
        "agent_max_concurrent_runs",
        "agent_max_completion_tokens",
        "chat_turn_lease_s",
    )
    @classmethod
    def _validate_agent_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Agent limits and turn lease must be greater than zero")
        return value

    @field_validator("agent_reasoning_effort", "openai_reasoning_effort")
    @classmethod
    def _validate_reasoning_effort(cls, value: str, info) -> str:
        if value and value not in {"none", "minimal", "low", "medium", "high"}:
            raise ValueError(f"{info.field_name.upper()} must be one of none, minimal, low, medium, high")
        return value

    @model_validator(mode="after")
    def _luna_effort_needs_responses(self) -> "Settings":
        name = self.openai_model.lower()
        luna = name == "gpt-6-luna" or name.startswith("gpt-6-luna-")
        if luna and self.openai_reasoning_effort not in ("", "none") and self.openai_api != "responses":
            raise ValueError("OPENAI_MODEL=gpt-6-luna with OPENAI_REASONING_EFFORT requires OPENAI_API=responses")
        return self

    @model_validator(mode="after")
    def _anthropic_agent_configured(self) -> "Settings":
        if self.agent_provider == "anthropic":
            if not self.anthropic_api_key:
                raise ValueError("AGENT_PROVIDER=anthropic requires ANTHROPIC_API_KEY")
            if not self.agent_model:
                raise ValueError("AGENT_PROVIDER=anthropic requires AGENT_MODEL (a Claude model id)")
        return self

    @property
    def agent_request_timeout_s(self) -> float:
        """Timeout mỗi request tool-calling tới provider: ngắn hơn AGENT_LLM_TIMEOUT_S 1 s để lỗi hết giờ
        do SDK báo (kèm giai đoạn connect/read) thay vì bị deadline của runner huỷ ngang."""
        return max(self.agent_llm_timeout_s - 1.0, 1.0)

    @property
    def effective_agent_model(self) -> str:
        return self.agent_model or self.openai_model

    @field_validator("crm_api_base_url", "crm_report_timezone", mode="before")
    @classmethod
    def _strip_crm(cls, value: str) -> str:
        return value.strip()

    @field_validator("crm_api_timeout_s", "crm_schema_cache_s")
    @classmethod
    def _validate_crm_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("CRM API timeout and schema cache must be greater than zero")
        return value

    @model_validator(mode="after")
    def _crm_report_configured(self) -> "Settings":
        if not self.crm_report_enabled:
            return self
        if not self.crm_api_base_url:
            raise ValueError("CRM_REPORT_ENABLED requires CRM_API_BASE_URL")
        # Cần dữ liệu múi giờ (tzdata hệ thống hoặc package tzdata) khi bật tool.
        try:
            ZoneInfo(self.crm_report_timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("CRM_REPORT_TIMEZONE must be an IANA timezone name") from None
        return self

    @model_validator(mode="after")
    def _agent_reserve_within_turn(self) -> "Settings":
        if not 0 <= self.agent_final_reserve_s < self.agent_turn_timeout_s:
            raise ValueError("AGENT_FINAL_RESERVE_S must be >= 0 and below AGENT_TURN_TIMEOUT_S")
        if self.chat_turn_lease_s <= self.agent_turn_timeout_s:
            raise ValueError("CHAT_TURN_LEASE_S must exceed AGENT_TURN_TIMEOUT_S")
        return self

    @field_validator("llm_prices_json")
    @classmethod
    def _validate_llm_prices(cls, value: str) -> str:
        # Sai dạng thì dừng khi khởi động thay vì tính chi phí sai âm thầm.
        try:
            parse_price_overrides(value)
        except (ValueError, TypeError) as error:
            raise ValueError(f"LLM_PRICES_JSON is invalid: {error}") from error
        return value

    @property
    def llm_price_overrides(self) -> dict[str, ModelPrice]:
        return parse_price_overrides(self.llm_prices_json)

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _normalize_origins(
        cls,
        value: str | list[str],
    ) -> list[str]:
        return _parse_origins(value)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

def get_db_settings() -> Settings:
    return get_settings()
