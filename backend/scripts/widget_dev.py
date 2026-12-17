"""Entrypoint DEV riêng, chỉ dùng key demo và bảng qs_widget_dev."""
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
import hmac
import logging
import os

from fastapi import FastAPI, Header, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import settings
from app.db.engine import engine
from app.db.session import get_chat_db_session
from app.modules.chatbot import dependencies as deps
from app.modules.chatbot.agent.setup import build_agent_runner
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.repositories.chat_session_repository import ChatTurnLeaseRepository
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository
from app.modules.chatbot.repositories.trace_repository import TraceRepository
from app.util.token_counter import count_tokens
from app.modules.chatbot.retrieval import Retriever, RetrieverConfig
from app.modules.chatbot.retrieval.coverage import load_technical_coverage
from app.modules.chatbot.routers.chat import router as chat
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.security.principal import PrincipalContext
from app.modules.chatbot.services import SessionTurnLease
from app.modules.chatbot.services.crm_widget import CRM_DEV_TENANT, WIDGET_INTEGRATION
from app.modules.chatbot.services.turn_history import TurnHistory
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from app.modules.learning_ai.feedback_router import router as feedback
from app.modules.learning_ai.privacy.pipeline import PrivacyPipeline
from app.modules.learning_ai.privacy.sensitivity_checker import CheckOutcome
from app.modules.learning_ai.repositories.drafts import DraftRepository
from app.modules.learning_ai.review.worker import embed_batch
from scripts.widget_supabase import lab_engine

CRM = settings.crm_widget_user_id_only
TENANT = CRM_DEV_TENANT if CRM else "qs_widget_dev"
EXPERT = "00000000-0000-4000-8000-000000000002"
log = logging.getLogger("uvicorn.error")


class TextSources:
    """Trả trích dẫn và phiên bản duyệt, không cấp quyền đọc ảnh Storage cho demo."""
    async def sign(self, assets):
        return {}


class DemoRules:
    """Bản DEV chỉ lọc theo mẫu, không áp dụng cho ingestion hoặc CRM thật."""
    model = "dev-regex-only"

    async def check(self, document):
        return CheckOutcome()


async def index_pending(factory, provider):
    while True:
        try:
            await embed_batch(factory, provider, settings.embedding_model)
        except Exception as exc:
            log.warning("DEV embedding failed: %s", type(exc).__name__)
        await asyncio.sleep(30)


async def purge_drafts(factory):
    while True:
        try:
            async with factory() as db:
                await DraftRepository(db).purge()
        except Exception as exc:
            log.warning("DEV draft cleanup failed: %s", type(exc).__name__)
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app):
    if settings.crm_review_drafts_enabled and not CRM:
        raise RuntimeError("Drafts require isolated CRM DEV")
    key = os.environ.get("CRM_WIDGET_API_KEY" if CRM else "QS_DEMO_KEY", "")
    if (len(key) < 48 or not settings.crm_review_enabled or not settings.openai_api_key
            or settings.embedding_dimensions != 1536 or settings.crm_chat_flow != ("agent" if CRM else "pipeline")):
        raise RuntimeError("Missing or invalid DEV configuration")
    if CRM:
        if (not settings.crm_widget_agent_ids or not settings.crm_review_experts.get("qs_technology")
                or settings.crm_api_base_url != "https://erp.qstcnc.com" or settings.crm_query_audit_log):
            raise RuntimeError("Invalid CRM DEV permissions or tool destination")
        settings.crm_review_experts = {TENANT: settings.crm_review_experts["qs_technology"]}
    else:
        settings.crm_review_experts = {TENANT: frozenset({EXPERT})}
    if settings.chat_tokenizer_warmup:
        count_tokens("QS", settings.openai_model)
    provider = OpenAIProvider(settings.openai_api_key, settings.openai_model, settings.embedding_model,
                              reasoning_effort=settings.openai_reasoning_effort or None,
                              chat_api=settings.openai_api, tool_api=settings.openai_api)
    async with AsyncExitStack() as stack:
        stack.push_async_callback(engine.dispose)
        stack.push_async_callback(provider.close)
        isolated = lab_engine(engine, schema=TENANT,
                              require_drafts=settings.crm_review_drafts_enabled,
                              require_review_lookup=settings.crm_review_semantic_key_enabled)
        if rollback:
            conn = await stack.enter_async_context(isolated.connect())
            tx = await conn.begin()
            stack.push_async_callback(tx.rollback)
            factory = async_sessionmaker(conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
        else:
            factory = async_sessionmaker(isolated, expire_on_commit=False, autoflush=False)
        traces = TraceRepository(factory) if CRM and settings.chat_trace_persist else None
        async with factory() as db:
            await db.execute(text("select 1 from verified_answers limit 1"))
            if traces is not None:
                await db.execute(text("select trace_id from qs_crm_dev.chat_traces limit 0"))
        repository = DocChunkV2Repository(session_factory=factory)
        if CRM:
            await load_technical_coverage(repository, logger=log)
        app.state.chatbot_provider = provider
        app.state.chatbot_asset_signer = TextSources()
        app.state.chatbot_analysis_stage = AnalysisStage(
            provider, timeout_s=30,
            fast_path_channel=ChannelType.CRM if CRM and settings.chat_analysis_fast_path_enabled else None,
        )
        app.state.chatbot_retriever = Retriever(provider, repository, RetrieverConfig.from_settings(settings))
        if CRM:
            # Không dùng lại cache schema giữa các phiên CRM.
            config = settings.model_copy(update={"crm_schema_cache_s": 0})
            app.state.chatbot_agent_runner = build_agent_runner(provider, app.state.chatbot_retriever, config)
        app.state.learning_privacy_pipeline = PrivacyPipeline(DemoRules())

        async def session():
            async with factory() as db:
                yield db

        async def disabled():
            raise HTTPException(404)

        async def identify(authorization: str = Header(default="")):
            token = deps.bearer_token(authorization) or ""
            if not hmac.compare_digest(token.encode(), key.encode()):
                raise HTTPException(401)
            return PrincipalContext(subject_id=WIDGET_INTEGRATION, principal_type="service", tenant_id=TENANT,
                                    authn_method="service_key", credential_id=TENANT)

        app.dependency_overrides.update({
            get_chat_db_session: session,
            deps.get_website_principal: disabled,
            deps.get_crm_principal: identify,
            deps.get_review_callback_principal: disabled,
            deps.get_turn_history: lambda: TurnHistory(factory),
            deps.get_turn_lease: lambda: SessionTurnLease(ChatTurnLeaseRepository(factory), settings.chat_turn_lease_s),
            deps.get_trace_repository: lambda: traces,
        })
        workers = [] if rollback else [asyncio.create_task(index_pending(factory, provider))]
        if not rollback and settings.crm_review_drafts_enabled:
            workers.append(asyncio.create_task(purge_drafts(factory)))
        try:
            yield
        finally:
            for worker in workers:
                worker.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            if rollback:
                log.info("Rolling back DEV smoke transaction (active=%s)", tx.is_active)


rollback = os.getenv("QS_CRM_ROLLBACK" if CRM else "QS_DEMO_ROLLBACK") == "1"
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
app.include_router(chat)
app.include_router(feedback)


@app.get("/health")
async def health():
    return {"status": "ok", "rollback": rollback}


class SerialSmoke:
    """Chỉ khi chạy smoke test, giữ một transaction cho toàn bộ luồng, gồm cả SSE."""
    def __init__(self, app):
        self.app = app
        self.lock = asyncio.Lock()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] == "/health":
            return await self.app(scope, receive, send)
        async with self.lock:
            await self.app(scope, receive, send)


if rollback:
    app.add_middleware(SerialSmoke)
