"""P1.4.5–6. Đối chứng cục bộ độc lập với API embedding và chat."""
import asyncio
import os
from uuid import uuid4

import pytest

from app.core.config import settings
from app.modules.chatbot.analysis.analyzer import build_analysis
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository
from app.modules.chatbot.retrieval import Retriever
from app.modules.chatbot.retrieval.evidence import rerank
from app.modules.chatbot.retrieval.review_lookup import lookup_hash, scoped_lookup
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import ConversationMessage
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from app.modules.chatbot.orchestration import collect_results
from app.modules.learning_ai.repositories.reviews import ReviewRepository
from app.modules.learning_ai.review.feedback import FeedbackService, ReviewError
from app.util.knowledge_key import knowledge_key
from scripts.review_lab_db import postgres
from tests.chatbot.agent_fakes import sub_query
from tests.chatbot.test_axis_lookup import make_state
from tests.chatbot.test_retrieval import _match
from tests.learning_ai.test_crm_review_postgres import seed

ORIGIN = "Trên F86, xem trạng thái ngõ vào ở đâu?"
REWRITE = "F86 xem trạng thái từng ngõ vào trên màn hình nào?"


def analyzed(query=REWRITE, attrs=(), origin=ORIGIN, intent="guide.operation"):
    state = make_state(origin, ChannelType.CRM)
    state.request_context = state.request_context.model_copy(update={
        "verified_tenant": "lab", "public_docs_only": True,
    })
    sq = sub_query(query, intent, ["F86"])
    sq["spec_attributes"] = list(attrs)
    state.analysis = build_analysis([sq])
    return state


def test_flags_default_off():
    for flag in ("crm_review_io_alias_enabled", "retrieval_section_rank_enabled"):
        assert type(settings).model_fields[flag].default is False


def test_io_alias_requires_same_original_and_history():
    a, b = analyzed(ORIGIN, ["io"]), analyzed()
    assert lookup_hash(a) and lookup_hash(a) != lookup_hash(b)
    assert lookup_hash(a) == lookup_hash(b, io_alias=True)
    assert lookup_hash(b) == lookup_hash(a, io_alias=True)
    assert lookup_hash(a) != lookup_hash(analyzed(origin=ORIGIN + " Không bật PLC."), io_alias=True)
    b.context.conversation.history = [ConversationMessage(role="user", content="F54?", message_id="1")]
    assert lookup_hash(a) != lookup_hash(b, io_alias=True)
    b.analysis.resumed = True
    assert lookup_hash(b, io_alias=True) is None


@pytest.mark.parametrize("kwargs", [
    {"query": "F86 trạng thái ngõ ra?"}, {"query": "F86 trạng thái?"},
    {"origin": "F86 xem ngõ vào và ngõ ra?"}, {"attrs": ["spindle"]},
    {"attrs": ["io", "spindle"]}, {"intent": "lookup.product_info"},
])
def test_do_not_infer_missing_signals(kwargs):
    assert lookup_hash(analyzed(**kwargs), io_alias=True) is None


@pytest.mark.parametrize("question,title,signal", [
    ("Bù mòn dao theo X?", "Màn hình OFFSET", "Tool set"),
    ("Thứ tự về gốc trục", "Parameter instructions", "Axis ho ing type"),
    ("Cần bao nhiêu xung/mm?", "Parameter instructions", "Axis pulse/mm"),
    ("Xem trạng thái ngõ ra", "Diagnostic page", "NC bit"),
])
def test_section_promotes_evidence_without_overriding_a_review(question, title, signal):
    docs = [_match(i) for i in range(1, 11)]
    docs[-1].section_title = title
    docs[-1].content = signal
    docs[-2].content = signal
    approved = _match(-1, vector=1, fused=1)
    approved.verified_key = "review"
    approved.verified_exact = True
    rows = [*docs, approved]
    assert rerank(rows, question, [])[1] != docs[-1]
    result = rerank(rows, question, [], section_rank=True)
    assert result[:2] == [approved, docs[-1]]
    assert result[-1] == docs[-2]
    assert rerank(rows, "Tìm USB", [], section_rank=True) == rerank(rows, "Tìm USB", [])


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="opt-in disposable pgvector")
def test_real_io_lookup_read_and_edit(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", True)
    monkeypatch.setattr(settings, "crm_review_io_alias_enabled", True)
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", True)
    asyncio.run(io_lab(monkeypatch))


async def io_lab(monkeypatch):
    class Embed:
        async def embed(self, texts):
            return [[1.0] + [0.0] * 1535 for _ in texts]

    scope = ("technical_docs", ["F86"], False)
    async with postgres() as factory:
        stage = ExecutionStage(retriever=Retriever(Embed(), DocChunkV2Repository(session_factory=factory)))

        async def publish(query, attrs):
            digest = scoped_lookup(lookup_hash(analyzed(query, attrs)), *scope)
            hid = (await seed(factory, uuid4(), question=query, tenant="lab"))["history_id"]
            key = knowledge_key(query, *scope)
            async with factory.begin() as db:
                repo = ReviewRepository(db)
                row = await repo.submit(tenant="lab", history_id=hid, sender="staff", action="edit",
                                        proposed="Test", key=key, base=0, route="direct", reason=None)
                assert await repo.publish(row, question=query, answer="Test", domain=scope[0],
                                          models=scope[1], internal=False, sources=[], approved_by="staff") == 1
                assert await repo.bind_lookup("lab", digest, key)
                await repo.resolve(row, status="published", actor="staff", correction=None, version=1)
            return key

        async def read(tenant="lab", public=True):
            state = analyzed()
            state.request_context = state.request_context.model_copy(update={
                "verified_tenant": tenant, "public_docs_only": public,
            })
            await stage.execute(state)
            results = collect_results(state.plan)
            assert results and not any(r.error for r in results)
            return [h.verified_key for r in results if r.retrieval for sub in r.retrieval.results
                    for h in sub.hits if h.verified_key]

        async def edit_target():
            state = analyzed()
            info = dict(question=REWRITE, domain=scope[0], models=scope[1], internal=False,
                        lookup=scoped_lookup(lookup_hash(state), *scope),
                        io_alias=scoped_lookup(lookup_hash(state, io_alias=True), *scope))
            async with factory() as db:
                return await FeedbackService(ReviewRepository(db), None, None, None, Embed())._matching_key("lab", info)

        old = await publish(ORIGIN, ["io"])
        assert await read() == [old]
        assert await edit_target() == old
        assert not await read("another")
        assert not await read(None)
        monkeypatch.setattr(settings, "crm_review_io_alias_enabled", False)
        assert not await read()
        await publish("Trạng thái ngõ vào F86?", [])
        monkeypatch.setattr(settings, "crm_review_io_alias_enabled", True)
        assert not await read()
        with pytest.raises(ReviewError) as error:
            await edit_target()
        assert error.value.code == "ambiguous_knowledge"
