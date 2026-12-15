"""Chạy từ backend bằng python -m scripts.review_lab. Không mount vào app chính."""
import argparse
import asyncio
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from uuid import UUID

import httpx
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text
from starlette.middleware.trustedhost import TrustedHostMiddleware

if __name__ == "__main__":
    # Mọi kết nối hợp lệ đều phải qua factory do Docker cấp, kể cả khi cấu hình máy trỏ ra ngoài.
    os.environ.update(DATABASE_URL="postgresql+asyncpg://disabled@127.0.0.1:1/disabled",
                      CRM_REVIEW_ENABLED="true", CRM_CHAT_FLOW="pipeline", DATABASE_ECHO="false",
                      OLLAMA_BASE_URL="http://127.0.0.1:11434/v1",
                      OLLAMA_MODEL=os.getenv("QS_LAB_OLLAMA_MODEL", "qwen3:1.7b"),
                      CRM_REVIEW_SIMILARITY=os.getenv("QS_LAB_SIMILARITY", "0.78"))

from app.core.config import settings
from app.db.session import get_chat_db_session
from app.modules.chatbot import dependencies as deps
from app.modules.chatbot.providers.openai import OpenAIProvider
from app.modules.chatbot.repositories.chat_session_repository import ChatTurnLeaseRepository
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository
from app.modules.chatbot.retrieval import Retriever, RetrieverConfig
from app.modules.chatbot.routers.chat import router as chat
from app.modules.chatbot.schemas.security.principal import PrincipalContext
from app.modules.chatbot.services import SessionTurnLease
from app.modules.chatbot.services.crm_widget import CALLBACK_INTEGRATION, WIDGET_INTEGRATION
from app.modules.chatbot.services.turn_history import TurnHistory
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from app.modules.chunking_loader import load_ingest_run as loader
from app.modules.learning_ai.feedback_router import router as feedback
from app.modules.learning_ai.ingestion.service import create_privacy_pipeline
from app.modules.learning_ai.review.worker import embed_batch
from app.util.embeddings import vector_literal
from scripts.review_lab_db import postgres

ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://[::1]:5173"]
CATALOG = Path(__file__).resolve().parents[2] / "data/ingest_runs/qs_catalog/curated-b3/build/doc_chunks_v2.jsonl"


class Ticket(BaseModel):
    history_id: UUID
    session_id: UUID
    question: str
    original: str
    proposed: str | None
    status: str
    answer: str | None
    version: int | None
    indexed: bool
    attempts: int
    # Như tin gửi CRM: chuyên gia thử phải gửi lại base_version trong quyết định (D-020).
    base_version: int
    reason: str | None
    current_answer: str | None


class Evidence(BaseModel):
    question: str
    version: int
    exact: bool
    similarity: float | None


def tenant(request: Request, authorization: str = Header(default="")) -> str:
    # Không nhận service key hoặc tenant người dùng chọn. Mỗi tab giữ một capability ngẫu nhiên.
    token = deps.bearer_token(authorization)
    if request.headers.get("origin") not in ORIGINS or not token:
        raise HTTPException(403)
    try:
        if UUID(token).version != 4:
            raise ValueError
    except ValueError:
        raise HTTPException(403) from None
    return "lab-" + sha256(token.encode()).hexdigest()


def principal(subject):
    def identify(scope: str = Depends(tenant)):
        return PrincipalContext(subject_id=subject, principal_type="service", tenant_id=scope,
                                authn_method="service_key", credential_id="local-lab")
    return identify


def create_lab(factory, provider, privacy):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST"],
                       allow_headers=["Authorization", "Content-Type"])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    app.state.chatbot_provider = provider
    app.state.chatbot_analysis_stage = AnalysisStage(provider, timeout_s=30)
    app.state.chatbot_retriever = Retriever(provider, DocChunkV2Repository(session_factory=factory),
                                            RetrieverConfig.from_settings(settings))
    app.state.learning_privacy_pipeline = privacy

    async def session():
        async with factory() as db:
            yield db

    async def disabled():
        raise HTTPException(404)

    app.dependency_overrides.update({
        get_chat_db_session: session,
        deps.get_website_principal: disabled,
        deps.get_crm_principal: principal(WIDGET_INTEGRATION),
        deps.get_review_callback_principal: principal(CALLBACK_INTEGRATION),
        deps.get_turn_history: lambda: TurnHistory(factory),
        deps.get_turn_lease: lambda: SessionTurnLease(ChatTurnLeaseRepository(factory), settings.chat_turn_lease_s),
        deps.get_trace_repository: lambda: None,
    })
    app.include_router(chat)
    app.include_router(feedback)

    @app.get("/lab/reviews")
    async def reviews(scope: str = Depends(tenant)) -> list[Ticket]:
        async with factory() as db:
            rows = await db.execute(text("""
                select r.history_id,h.session_id,h.query_origin as question,h.answer as original,
                       r.proposed,r.status,r.published_version as version,
                       case when r.status='published' then coalesce(r.correction,r.proposed,h.answer) end as answer,
                       v.embedding is not null as indexed,coalesce(v.embed_attempts,0) as attempts,
                       r.base_version,r.review_reason as reason,
                       case when r.status='pending' then v.answer end as current_answer
                from crm_reviews r join chat_history h on h.id=r.history_id
                left join verified_answers v on v.tenant_id=r.tenant_id and v.knowledge_key=r.knowledge_key
                where r.tenant_id=:tenant order by (r.status='pending') desc,r.created_at desc limit 100
            """), {"tenant": scope})
            return [Ticket.model_validate(row) for row in rows.mappings()]

    @app.get("/lab/evidence/{history_id}")
    async def evidence(history_id: UUID, scope: str = Depends(tenant)) -> list[Evidence]:
        async with factory() as db:
            snapshot = await db.scalar(text("""
                select h.retrieval_snapshot from chat_history h join chat_sessions s on h.session_id=s.id
                where h.id=:history_id and s.tenant_id=:tenant
            """), {"history_id": history_id, "tenant": scope})
        if snapshot is None:
            raise HTTPException(404)
        return [Evidence(question=c["section_title"].removeprefix("Đã xác nhận · "),
                         version=int(c["doc_version"]), exact=c["score"] == 1,
                         similarity=None if c["score"] == 1 else c["similarity"])
                for c in snapshot.get("chunks", []) if c.get("verified_key")
                and any(use.get("prompt_chars") for use in c.get("uses", []))]

    return app


async def seed_catalog(factory, provider, *, catalog=False):
    if not catalog:
        sample = "Dữ liệu mẫu để kiểm thử. Bộ điều khiển CNC F86 điều khiển 6 trục."
        vector, = await provider.embed([sample])
        async with factory.begin() as db:
            await db.execute(text("""
                insert into doc_chunks_v2(doc_id,doc_version,doc_title,doc_type,lang,chunk_key,chunk_index,
                    chunk_role,chunk_type,domain,product_models,section_title,content,embed_text,embedding,
                    embedding_model,content_hash,audience,source,review_status)
                values ('example','1','F86','manual','vi','axes',0,'standalone','text','product_catalog',
                    array['F86'],'F86 · Mẫu thử',:sample,:sample,cast(cast(:vector as text) as vector),
                    :model,:hash,'public','manual','approved')
            """), dict(sample=sample, vector=vector_literal(vector), model=settings.embedding_model,
                       hash=sha256(sample.encode()).hexdigest()))
        return
    # Chỉ bản sao thử được giả lập trạng thái approved, không sửa file ingest hay DB thật.
    rows = [dict(row, review_status="approved", assets=[]) for row in loader.read_rows(CATALOG)
            if row["audience"] == "public" and row["is_active"]]
    indexes = loader.to_embed(rows, False)
    vectors = await loader.embed(rows, indexes, provider.embed, settings.embedding_dimensions)
    async with factory.begin() as db:
        await loader.apply_rows(db, rows, vectors, settings.embedding_model)


async def index_loop(factory, provider):
    while True:
        try:
            count = await embed_batch(factory, provider, settings.embedding_model)
        except Exception as exc:
            print("Embedding chưa thành công", type(exc).__name__, flush=True)
            count = 0
        await asyncio.sleep(0 if count else 2)


@contextmanager
def local_ollama():
    def ready():
        try:
            return httpx.get("http://127.0.0.1:11434/api/tags", timeout=2, trust_env=False).is_success
        except httpx.HTTPError:
            return False

    child = None
    try:
        if not ready():
            import time
            child = subprocess.Popen(["ollama", "serve"], env={**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"},
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(40):
                if ready():
                    break
                time.sleep(.25)
            else:
                raise RuntimeError("Ollama chưa sẵn sàng")
        yield
    finally:
        if child and child.poll() is None:
            child.terminate()
            child.wait(timeout=10)


async def run(catalog=False):
    if not settings.openai_api_key or settings.embedding_dimensions != 1536:
        raise SystemExit("Cần cấu hình OpenAI và embedding 1536 chiều trong backend")
    if catalog and not CATALOG.exists():
        raise SystemExit(f"Thiếu catalog cục bộ {CATALOG}")
    async with postgres() as factory:
        provider = OpenAIProvider(settings.openai_api_key, settings.openai_model, settings.embedding_model,
                                  reasoning_effort=settings.openai_reasoning_effort or None,
                                  chat_api=settings.openai_api, tool_api=settings.openai_api)
        privacy, checker = create_privacy_pipeline(settings)
        try:
            await seed_catalog(factory, provider, catalog=catalog)
            app = create_lab(factory, provider, privacy)
            worker = asyncio.create_task(index_loop(factory, provider))
            try:
                await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8791, proxy_headers=False)).serve()
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
        finally:
            await provider.close()
            await checker.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", action="store_true",
                        help="Gửi các chunk public của catalog cục bộ đến OpenAI để embedding và hỏi đáp")
    args = parser.parse_args()
    with local_ollama():
        asyncio.run(run(args.catalog))
