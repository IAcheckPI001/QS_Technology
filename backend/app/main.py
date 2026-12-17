

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.api.middleware.request_context import RequestContextMiddleware
from app.core.config import settings
from app.core.logging import configure_logging
from app.util.token_counter import count_tokens
from app.modules.chatbot.agent.setup import build_agent_runner
from app.modules.chatbot.providers.anthropic import AnthropicProvider
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.providers.supabase_storage import AssetSigner
from app.modules.chatbot.extraction.registry import extend_technical_coverage
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository, MatchV2Options
from app.modules.chatbot.retrieval import QueryEmbedder, Retriever, RetrieverConfig
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.stages.answer_composer import AnswerComposer
from app.modules.learning_ai.ingestion.service import PrivacyConfigurationError, create_privacy_pipeline

logger = logging.getLogger(__name__)


def build_doc_repository() -> DocChunkV2Repository:
    """Repository tra cứu của chat: `doc_chunks_v2` (D-009), mặc định production của `MatchV2Options`."""
    return DocChunkV2Repository(MatchV2Options(approved_only=settings.retrieval_approved_only))


def build_retriever(embedder: QueryEmbedder, repository: DocChunkV2Repository) -> Retriever:
    return Retriever(embedder, repository, RetrieverConfig.from_settings(settings))


async def load_technical_coverage(repository: DocChunkV2Repository) -> list[str]:
    """Thêm vào registry các model có tài liệu kỹ thuật trong `doc_chunks_v2`; lỗi DB thì giữ registry tĩnh."""
    try:
        added = extend_technical_coverage(await repository.technical_docs_models())
    except Exception:
        logger.warning("Không nạp được coverage technical_docs từ doc_chunks_v2; dùng registry tĩnh", exc_info=True)
        return []
    logger.info(
        "Coverage technical_docs từ doc_chunks_v2 (approved_only=%s): thêm %s",
        repository.options.approved_only, ", ".join(added) or "không model nào",
    )
    return added


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    provider = None
    retriever = None
    if settings.openai_api_key:
        if settings.chat_tokenizer_warmup:
            count_tokens("QS", settings.openai_model)
        provider = OpenAIProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            embedding_model=settings.embedding_model,
            reasoning_effort=settings.openai_reasoning_effort or None,
            tool_call_timeout_s=settings.agent_request_timeout_s,
            chat_api=settings.openai_api,
            tool_api=settings.openai_api,
        )
        logger.info(
            "OpenAI provider: model=%s, api=%s, reasoning_effort=%s",
            settings.openai_model, settings.openai_api, settings.openai_reasoning_effort or "default",
        )
        repository = build_doc_repository()
        retriever = build_retriever(provider, repository)
        await load_technical_coverage(repository)
    agent_runner = None
    agent_provider = None
    if provider is not None and settings.crm_chat_flow == "agent":
        if settings.agent_provider == "anthropic":
            if settings.agent_max_completion_tokens < 4000:
                logger.warning(
                    "AGENT_MAX_COMPLETION_TOKENS=%d quá thấp cho Claude: thinking tính vào trần đầu ra, nên đặt từ 4000",
                    settings.agent_max_completion_tokens,
                )
            agent_provider = AnthropicProvider(
                api_key=settings.anthropic_api_key,
                model=settings.agent_model,
                reasoning_effort=settings.agent_reasoning_effort or None,
                tool_call_timeout_s=settings.agent_request_timeout_s,
            )
        elif (settings.effective_agent_model != settings.openai_model
                or settings.agent_openai_api == "responses" or settings.agent_reasoning_effort):
            # Model riêng cho vòng lặp agent; luồng website và stage phân tích giữ OPENAI_MODEL.
            agent_provider = OpenAIProvider(
                api_key=settings.openai_api_key,
                model=settings.effective_agent_model,
                embedding_model=settings.embedding_model,
                reasoning_effort=settings.agent_reasoning_effort or None,
                tool_call_timeout_s=settings.agent_request_timeout_s,
                tool_api=settings.agent_openai_api,
            )
        # Provider/tool không đủ điều kiện thì ToolConfigurationError dừng khởi động.
        agent_runner = build_agent_runner(provider, retriever, settings, agent_provider=agent_provider)
        logger.info(
            "CRM chat flow: agent (provider=%s, model=%s, api=%s, tools=%s)",
            settings.agent_provider, agent_runner.model,
            "anthropic_messages" if settings.agent_provider == "anthropic" else settings.agent_openai_api,
            ", ".join(agent_runner.tool_names),
        )
    # Dùng chung một client HTTP cho mọi request; đóng khi tắt dịch vụ.
    asset_signer = AssetSigner.from_settings(settings)
    if settings.chat_sources_enabled and asset_signer is None:
        logger.warning("CHAT_SOURCES_ENABLED=true nhưng thiếu SUPABASE_URL hoặc SUPABASE_SERVICE_ROLE_KEY: tắt event sources")
    application.state.chatbot_asset_signer = asset_signer
    application.state.chatbot_provider = provider
    application.state.chatbot_retriever = retriever
    application.state.chatbot_agent_runner = agent_runner
    application.state.chatbot_analysis_stage = (
        AnalysisStage(provider, fast_path_channel=ChannelType.WEBSITE)
        if provider is not None and settings.chat_analysis_fast_path_enabled else None
    )

    website_test_providers: dict[str, OpenAIProvider] = {}
    application.state.website_test_analysis = None
    application.state.website_test_composer = None
    if provider is not None and settings.flow_test_enabled:
        analysis_effort = settings.flow_test_website_analysis_effort
        answer_effort = settings.flow_test_website_answer_effort
        prompt_version = settings.flow_test_website_answer_prompt
        for effort in {analysis_effort, answer_effort} - {"baseline"}:
            website_test_providers[effort] = OpenAIProvider(
                api_key=settings.openai_api_key, model="gpt-6-luna", reasoning_effort=effort,
                chat_api="responses", tool_api="responses",
            )
        if analysis_effort != "baseline":
            application.state.website_test_analysis = AnalysisStage(website_test_providers[analysis_effort])
        if answer_effort != "baseline" or prompt_version != "baseline":
            application.state.website_test_composer = AnswerComposer(
                website_test_providers.get(answer_effort, provider), prompt_version=prompt_version,
            )
        logger.info(
            "Website flow test: analysis_effort=%s answer_effort=%s answer_prompt=%s",
            analysis_effort, answer_effort, prompt_version,
        )

    privacy_provider = None
    application.state.learning_privacy_pipeline = None
    if settings.learning_api_enabled or settings.crm_review_enabled:
        try:
            pipeline, privacy_provider = create_privacy_pipeline(settings)
            application.state.learning_privacy_pipeline = pipeline
            logger.info("learning privacy enabled with Ollama model=%s", settings.ollama_model)
        except PrivacyConfigurationError:
            logger.warning("learning privacy unavailable; requests requiring checks will return 503")
    try:
        yield
    finally:
        if provider is not None:
            await provider.close()
        if agent_provider is not None:
            await agent_provider.close()
        for website_test_provider in website_test_providers.values():
            await website_test_provider.close()
        if privacy_provider is not None:
            await privacy_provider.close()
        if asset_signer is not None:
            await asset_signer.close()
        # Tạo lười ở route /workspace/documents/{doc_id}/pdf (chỉ khi cờ bật và có người bấm xem PDF).
        crm_document_tree = getattr(application.state, "crm_document_tree", None)
        if crm_document_tree is not None:
            await crm_document_tree.close()

def create_app() -> FastAPI:
    app = FastAPI(title="QS Chatbot API", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Accept",
            "Authorization",
            "Idempotency-Key",
            "X-Request-ID",
            "X-CSRF-Token",
        ],
        expose_headers=["X-Request-ID"],
    )

    app.include_router(api_router)
    
    return app

configure_logging(settings.log_level)
fastapi_app = create_app()  # dùng cho include_router, dependency_overrides
# Lớp NGOÀI CÙNG: chạy `uvicorn app.main:app`
app = RequestContextMiddleware(
    fastapi_app,
    trust_incoming_request_id= settings.TRUST_PROXY_REQUEST_ID,  # chỉ bật khi reverse proxy luôn ghi đè X-Request-ID
)
