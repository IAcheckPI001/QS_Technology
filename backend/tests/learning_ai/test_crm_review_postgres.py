"""Opt-in. Chỉ chạy trên container mới, không nhận URL database từ bên ngoài."""
import asyncio
import json
import os
import zlib
from statistics import median
from time import perf_counter
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text

from scripts.review_lab_db import postgres
from app.core.config import settings
from app.db.models.history import ChatHistory
from app.db.models.session import ChatSession
from app.db.session import get_chat_db_session
from app.modules.chatbot.dependencies import get_service_auth_service
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository
from app.modules.chatbot.retrieval import Retriever
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.services.chat_service import ChatbotService
from app.modules.chatbot.services.turn_history import TurnHistory
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from app.modules.chatbot.services import ServiceAuthService
from app.modules.chatbot.services.crm_widget import CALLBACK_INTEGRATION, REVIEWER_ID, WIDGET_INTEGRATION
from app.modules.learning_ai.feedback_router import router
from app.modules.learning_ai.repositories.reviews import ReviewRepository
from app.modules.learning_ai.review.worker import deliver_one, embed_batch
from tests.chatbot.test_chat_routes import FakeServiceKeyStore
from tests.chatbot.test_retrieval import _request
from tests.chatbot.agent_fakes import ScriptedToolProvider, analysis_output, sub_query
from tests.chatbot.builders import make_inbound, make_request_context, make_service_principal
from tests.learning_ai.builders import reviewing
from tests.learning_ai.test_privacy_pipeline import _pipeline

pytestmark = pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="opt-in disposable pgvector")


def test_widget_lab_new_session_uses_published_source(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_similarity", 0.78)
    asyncio.run(widget_lab())


@pytest.mark.parametrize("evidence", [False, True])
def test_widget_review_lookup_guards(monkeypatch, evidence):
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", evidence)
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", True)
    monkeypatch.setattr(settings, "crm_review_experts", {})
    monkeypatch.setattr(settings, "crm_review_similarity", 0.95)
    asyncio.run(widget_lab(strict=True))


async def widget_lab(strict=False):
    from scripts.review_lab import create_lab, seed_catalog
    from tests.chatbot.test_chat_routes import _events

    first = "F86 có bao nhiêu trục?"
    other = "Số trục của F86 là bao nhiêu?"
    corrected = "F86 điều khiển 6 trục. Bản thử QST."
    prompts = []

    class Provider(ScriptedToolProvider):
        async def embed(self, texts):
            return [([0.9, 0.4] if t == other else [1.0, 0.0]) + [0.0] * 1534 for t in texts]

        async def stream_chat(self, messages):
            prompts.append(messages[-1]["content"])
            yield "Bản đầu"

    spindle = "F86 có bao nhiêu trục chính?"
    questions = [first, other, other]
    if strict:
        questions.extend([other, spindle, first, other, first])

    def analysis(q):
        sq = sub_query(q, "lookup.product_info", ["F86"])
        if strict:
            sq["spec_attributes"] = ["spindle" if q == spindle else "max_axis"]
        return analysis_output(sq)

    provider = Provider(analysis_outputs=[analysis(q) for q in questions])
    async with postgres() as factory:
        await seed_catalog(factory, provider)
        app = create_lab(factory, provider, _pipeline(reviewing())[0])
        headers = {"origin": "http://localhost:5173", "authorization": f"Bearer {uuid4()}"}
        root = "/chat/crm/reviews"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1",
                                     headers=headers) as client:
            async def ask(question):
                res = await client.post("/chat/crm", json={"user_id": "staff", "message": {"text": question}})
                assert res.status_code == 200, res.text
                event, done = _events(res.text)[-1]
                assert event == "done", done
                return done

            assert (await client.get("/lab/reviews", headers={"origin": "https://other.test"})).status_code == 403
            turn = await ask(first)
            ticket = dict(session_id=turn["session_id"], history_id=turn["history_id"], user_id="staff",
                          action="edit", proposed=corrected)
            # D-020: nhân viên Sửa rồi Xác nhận thì xuất bản ngay, vector ghi cùng lúc.
            result = await client.post(root, json=ticket)
            assert result.json() == {"history_id": turn["history_id"], "status": "published",
                                     "answer": corrected, "version": 1, "reason": None}, result.text
            assert (await client.get("/lab/reviews")).json()[0]["proposed"] == corrected
            assert await embed_batch(factory, provider, settings.embedding_model) == 0
            assert (await client.get("/lab/reviews")).json()[0]["indexed"]
            next_turn = await ask(other)
            assert turn["session_id"] != next_turn["session_id"]
            assert corrected in prompts[-1].split("<sources>")[-1]
            assert '"verified":true' in prompts[-1].replace(" ", "")
            link = "/lab/evidence/" + next_turn["history_id"]
            evidence = (await client.get(link)).json()
            assert evidence[0]["question"] == first and evidence[0]["exact"] is strict
            if not strict:
                assert .8 < evidence[0]["similarity"] < .99
            original = client.headers["authorization"]
            client.headers["authorization"] = f"Bearer {uuid4()}"
            assert (await client.get(link)).status_code == 404
            assert (await client.get("/lab/reviews")).json() == []
            await ask(other)
            assert corrected not in prompts[-1]
            if strict:
                client.headers["authorization"] = original
                ask_expert = dict(ticket, history_id=next_turn["history_id"], session_id=next_turn["session_id"],
                                  action="ask")
                del ask_expert["proposed"]
                pending = await client.post(root, json=ask_expert)
                assert pending.json()["status"] == "pending", pending.text
                correction = "F86 điều khiển 6 trục. Đính chính của chuyên gia."
                result = await client.post(f'{root}/{next_turn["history_id"]}/decision', json=dict(
                    reviewer_id=REVIEWER_ID, correction=correction, decision="approve", version=1))
                assert result.json()["version"] == 2, result.text
                updated = await ask(other)
                assert correction in prompts[-1] and corrected not in prompts[-1]
                updated_link = "/lab/evidence/" + updated["history_id"]
                assert (await client.get(updated_link)).json()[0]["version"] == 2
                corrected = correction
                await ask(spindle)
                assert corrected not in prompts[-1]  # vectơ giống hệt
                lost = await ask(spindle)  # phân tích làm mất "chính"
                assert corrected not in prompts[-1]
                rejected = await client.post(root, json=dict(ticket, history_id=lost["history_id"],
                                                              session_id=lost["session_id"]))
                assert rejected.status_code == 422, rejected.text
                async with factory.begin() as db:
                    assert await db.scalar(text("select count(*) from crm_review_lookups")) == 1
                    await db.execute(text("update doc_chunks_v2 set content_hash=repeat('b',64)"))
                await ask(other)
                assert corrected not in prompts[-1]
                await check_conflicting_answers(factory, first, other)
                turn = await ask(first)
                assert corrected not in prompts[-1] and "Bản khác" not in prompts[-1]
                rejected = await client.post(root, json=dict(ticket, history_id=turn["history_id"],
                                                              session_id=turn["session_id"]))
                assert rejected.status_code == 409, rejected.text


async def check_conflicting_answers(factory, first, other):
    from app.util.knowledge_key import knowledge_key

    async with factory() as db:
        tenant, old = (await db.execute(text("select tenant_id,knowledge_key from verified_answers"))).one()
    scope = ("product_catalog", ["F86"], False)
    assert old == knowledge_key(first, *scope)
    new = knowledge_key(other, *scope)
    hid = (await seed(factory, uuid4(), question=other, tenant=tenant))["history_id"]
    async with factory.begin() as db:
        reviews = ReviewRepository(db)
        row = await reviews.submit(tenant=tenant, history_id=hid, sender="staff", action="edit",
                                   proposed="Bản khác", key=new, base=0, route="direct", reason=None)
        assert await reviews.publish(row, question=other, answer="Bản khác", domain=scope[0],
                                     models=scope[1], internal=False, sources=[], approved_by="staff") == 1
        await reviews.resolve(row, status="published", actor="staff", correction=None, version=1)
        await db.execute(text("update doc_chunks_v2 set content_hash=(select sources->0->>'hash' "
                              "from verified_answers where knowledge_key=:old)"), {"old": old})

    async def bind(key):
        async with factory.begin() as db:
            return await ReviewRepository(db).bind_lookup(tenant, "a" * 64, key)

    assert sorted(await asyncio.gather(bind(old), bind(new))) == [False, True]


async def seed(factory, session, question="Bảo trì F86 thế nào?", answer="Kiểm tra định kỳ [S1].",
               user="hieu", tenant="qs_technology", **extra):
    history_id = uuid4()
    snapshot = {"retrieval_status": "ok", "public_docs_only": True, "product_models": ["F86"],
                "chunks": [], **extra}
    async with factory.begin() as db:
        if not await db.get(ChatSession, session):
            db.add(ChatSession(id=session, principal_type="service", subject_id=WIDGET_INTEGRATION,
                               tenant_id=tenant, acting_user_id=user, channel="crm"))
            # Schema lab có khóa ngoại tới phiên. ORM không khai báo quan hệ giữa hai model.
            await db.flush()
        db.add(ChatHistory(id=history_id, session_id=session, query_origin=question, normalized_query=question,
                           channel="crm", answer=answer, model="fake-ai", retrieval_snapshot=snapshot))
    return {"history_id": str(history_id), "session_id": str(session), "user_id": user}


def test_postgres_api_and_races(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_experts", {})  # Hợp đồng callback cũ.
    monkeypatch.setattr(settings, "crm_review_website_enabled", True)
    asyncio.run(scenario())


class Embedder:
    """Vector theo chủ đề để điều khiển câu gần nghĩa; câu khác chủ đề không gần nhau."""

    async def embed(self, texts):
        def axis(t):
            t = t.lower()
            if "bảo trì" in t:
                return 0
            if "vệ sinh" in t:
                return 1
            if "lắp đặt" in t:
                return 2
            return 3 + zlib.crc32(t.encode()) % 1500
        return [[1.0 if i == axis(t) else 0.0 for i in range(1536)] for t in texts]


def test_widget_expert(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_experts", {"qs_technology": {
        "00000000-0000-4000-8000-000000000002", REVIEWER_ID,
    }})

    async def run():
        async with postgres() as factory:
            await widget_expert_scenario(factory, "qs_technology")
            # Một nhân viên khác, phiên hoàn toàn mới: đáp án đã duyệt vào đúng prompt.
            prompts = []

            class Provider(ScriptedToolProvider):
                async def stream_chat(self, messages):
                    prompts.append(messages[-1]["content"])
                    yield "Câu trả lời [S1]"

            session = uuid4()
            async with factory.begin() as db:
                db.add(ChatSession(id=session, principal_type="service", subject_id=WIDGET_INTEGRATION,
                                   tenant_id="qs_technology", acting_user_id="reader", channel="crm"))
                await db.execute(text("update crm_reviews set status='pending' where status='rejected'"))
                assert await ReviewRepository(db).claim(widget_tenants=settings.crm_review_experts) is None
            q = "Bảo trì F86 thế nào?"
            provider = Provider(analysis_outputs=[analysis_output(sub_query(q, "guide.installation", ["F86"]))])
            retriever = Retriever(Embedder(), DocChunkV2Repository(session_factory=factory))
            service = ChatbotService(provider, TurnHistory(factory), execution_stage=ExecutionStage(retriever=retriever))
            inbound = make_inbound(q, session_id=session, channel=ChannelType.CRM)
            stream = service.stream_reply(inbound, make_service_principal("reader", WIDGET_INTEGRATION),
                                          make_request_context(ChannelType.CRM))
            assert [part async for part in stream]
            assert "Bản chuyên gia đã duyệt" in prompts[-1].split("<sources>")[-1]

    asyncio.run(run())


async def widget_expert_scenario(factory, tenant):
    app = FastAPI()
    app.include_router(router)
    keys = FakeServiceKeyStore()

    async def db_session():
        async with factory() as db:
            yield db

    def auth(integration, scope=tenant):
        return {"Authorization": "Bearer " + keys.issue(integration_id=integration, tenant_id=scope)}

    app.dependency_overrides[get_chat_db_session] = db_session
    app.dependency_overrides[get_service_auth_service] = lambda: ServiceAuthService(keys)
    app.state.chatbot_provider = Embedder()
    app.state.learning_privacy_pipeline, _ = _pipeline(reviewing())
    expert = "00000000-0000-4000-8000-000000000002"
    root = "/chat/crm/reviews"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test",
                                 headers=auth(WIDGET_INTEGRATION)) as client:
        async def post(path, user=expert, headers=None, **body):
            return await client.post(root + path, headers=headers, json=dict(user_id=user, **body))

        assert (await post("/access")).json() == {"role": "expert"}
        assert (await post("/access", "hieu")).json() == {"role": "staff"}
        assert (await post("/pending", "hieu")).status_code == 403
        assert (await post("/pending", headers=auth("crm_sales"))).status_code == 403
        assert (await post("/pending", headers=auth(WIDGET_INTEGRATION, "other"))).status_code == 403
        assert (await post("/pending", role="expert")).status_code == 422
        staff = await seed(factory, uuid4(), tenant=tenant)
        session = uuid4()
        own = await seed(factory, session, tenant=tenant, user=expert)
        assert (await client.post(root, json={**staff, "user_id": expert, "action": "edit",
                                             "proposed": "Giả mạo"})).status_code == 404
        assert (await client.post(root, json={**own, "action": "ask"})).status_code == 403
        assert (await client.post(root, json={**staff, "action": "ask"})).json()["status"] == "pending"
        [row] = (await post("/pending")).json()
        assert row["history_id"] == staff["history_id"] and row["base_version"] == 0
        path = "/" + row["history_id"]
        assert (await post(path + "/resolve", "hieu", decision="approve", version=0)).status_code == 403
        assert (await post(path + "/resolve", decision="approve", version=0, reviewer_id=expert)).status_code == 422
        legacy = await client.post(root + path + "/decision", headers=auth(CALLBACK_INTEGRATION),
                                   json=dict(reviewer_id=REVIEWER_ID, decision="approve", version=0))
        assert legacy.status_code == 403
        edit = {**own, "action": "edit", "proposed": "Bản sửa từ chuyên gia"}
        assert (await client.post(root, json=edit)).json()["version"] == 1
        assert (await client.post(root, json=edit)).json()["version"] == 1
        assert (await post(path + "/resolve", decision="approve", version=0)).status_code == 409
        [new] = (await post("/pending")).json()
        assert new["base_version"] == 1 and new["current_answer"] == edit["proposed"]
        correction = "Bản chuyên gia đã duyệt"
        approve = dict(decision="approve", version=1, correction=correction)
        for _ in range(2):
            assert (await post(path + "/resolve", **approve)).json()["version"] == 2
        assert (await post(path + "/resolve", REVIEWER_ID, **approve)).status_code == 409
        assert (await post("/pending")).json() == []
        data = await post("/status", "hieu", session_id=staff["session_id"])
        assert data.json()[0]["answer"] == correction
        # Câu mới có vector ngay trong lần duyệt, không chạy worker.
        for decision in ("approve", "reject"):
            turn = await seed(factory, uuid4(), tenant=tenant, question="Có cần vệ sinh F86?")
            assert (await client.post(root, json={**turn, "action": "ask"})).status_code == 200
            res = await post("/" + turn["history_id"] + "/resolve", decision=decision,
                             version=0 if decision == "approve" else 1)
            assert res.json()["status"] == ("published" if decision == "approve" else "rejected")
        async with factory() as db:
            count = await db.scalar(text("""
                select count(*) from verified_answers v join crm_reviews r on r.history_id=v.review_id
                where v.tenant_id=:tenant and v.approved_by='expert' and r.reviewer_id=:expert
                and v.embedding is not null
            """), {"tenant": tenant, "expert": expert})
            assert count == 2
        retriever = Retriever(Embedder(), DocChunkV2Repository(session_factory=factory))
        for question in ("Bảo trì F86 thế nào?", "Cách bảo trì F86?"):
            request = _request(models=("F86",))
            request.queries[0].query = question
            request.verified_tenant = tenant
            hit = (await retriever.search([request])).hits[0]
            assert hit.content == correction and hit.verified_by == "expert"


async def scenario():
    async with postgres() as factory:
        app = FastAPI()
        app.include_router(router)
        keys = FakeServiceKeyStore()

        async def db_session():
            async with factory() as db:
                yield db

        app.dependency_overrides[get_chat_db_session] = db_session
        app.dependency_overrides[get_service_auth_service] = lambda: ServiceAuthService(keys)
        widget = {"Authorization": "Bearer " + keys.issue(integration_id=WIDGET_INTEGRATION)}
        callback = {"Authorization": "Bearer " + keys.issue(integration_id=CALLBACK_INTEGRATION)}
        other = {"Authorization": "Bearer " + keys.issue(integration_id=CALLBACK_INTEGRATION, tenant_id="other")}
        url = "/chat/crm/reviews"
        session = uuid4()
        first = await seed(factory, session)
        second = await seed(factory, session)
        third = await seed(factory, session, question="F86 có cần vệ sinh?")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
            async def submit(turn, action="ask", **edits):
                return await client.post(url, json={**turn, "action": action, **edits}, headers=widget)

            async def decide(turn, value=None, headers=callback, reviewer=REVIEWER_ID, decision="approve", version=0):
                return await client.post(f"{url}/{turn['history_id']}/decision", headers=headers, json=dict(
                    reviewer_id=reviewer, decision=decision, correction=value, version=version))

            async def read(turn):
                return await client.post(f"{url}/status", headers=widget,
                                         json=dict(session_id=turn["session_id"], user_id=turn["user_id"],
                                                   history_ids=[turn["history_id"]]))

            async def count(table):
                async with factory() as db:
                    return await db.scalar(text(f"select count(*) from {table}"))

            assert (await client.post(url, json={**first, "action": "ask"})).status_code == 401
            assert (await submit(first, user_id="other")).status_code == 404
            assert (await submit(first, session_id=str(uuid4()))).status_code == 404
            assert (await submit(first, "edit", proposed=" ")).status_code == 422
            assert (await submit(first, "confirm", proposed="thay")).status_code == 422
            assert (await submit(first)).status_code == 503
            app.state.learning_privacy_pipeline, _ = _pipeline(reviewing())
            # Không kiểm được câu gần nghĩa thì không ghi gì (fail-closed).
            failed = await submit(third, "confirm")
            assert (failed.status_code, failed.json()["detail"]["code"]) == (503, "similarity_check_unavailable")
            assert await count("crm_reviews") == 0
            app.state.chatbot_provider = Embedder()
            responses = await asyncio.gather(*(submit(first) for _ in range(8)))
            assert all(r.status_code == 200 and r.json()["status"] == "pending" for r in responses)
            assert responses[0].json()["reason"] is None
            assert (await submit(first, "confirm")).status_code == 409
            # Nhân viên Sửa hoặc Xác nhận câu chưa có thì xuất bản ngay.
            assert (await submit(second, "edit", proposed="Nội dung mới")).json() == {
                "history_id": second["history_id"], "status": "published", "answer": "Nội dung mới", "version": 1,
                "reason": None}
            assert (await submit(third, "confirm")).json()["version"] == 1
            assert (await read(first)).json()[0]["status"] == "pending"
            assert (await read({**first, "user_id": "other"})).status_code == 404
            assert (await decide(first, headers=widget)).status_code == 403
            assert (await decide(first, headers=other)).status_code == 404
            assert (await decide(first, reviewer="other")).status_code == 403
            assert (await decide(second)).status_code == 404
            assert (await decide(third)).status_code == 404

            sent = []

            def receive(req):
                msg = json.loads(req.content)
                assert req.headers["Idempotency-Key"] == f"{msg['request_id']}:{msg['current_version']}"
                assert msg["user_id"] == REVIEWER_ID and msg["sender_id"] == "hieu"
                assert msg["model"] == "fake-ai" and msg["sender"] == "nhân viên"
                sent.append(msg)
                return httpx.Response(200)

            async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as crm:
                await asyncio.gather(*(deliver_one(factory, crm, "https://test/review") for _ in range(5)))
            # Chỉ yêu cầu chờ chuyên gia được gửi, kèm bản đang dùng (v1 xuất bản sau khi Hỏi).
            [message] = sent
            assert message["request_id"] == first["history_id"] and message["reason"] is None
            assert (message["current_answer"], message["current_version"]) == ("Nội dung mới", 1)
            assert (await decide(first, "Câu trả lời cũ", version=0)).json()["detail"]["code"] == "review_outdated"
            # Nhân viên bổ sung bản v1 sau khi tin đã gửi: quyết định trên v1 không ghi đè, gửi lại với v2.
            extra = await seed(factory, session)
            assert (await submit(extra, "edit", proposed="Nội dung mới. Thêm ý.")).json()["version"] == 2
            stale = (await decide(first, "Câu trả lời cũ", version=1)).json()
            assert (stale["status"], stale["reason"]) == ("pending", "concurrent_update")
            async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as crm:
                assert await deliver_one(factory, crm, "https://test/review")
            assert (sent[-1]["request_id"], sent[-1]["reason"]) == (first["history_id"], "concurrent_update")
            assert (sent[-1]["current_answer"], sent[-1]["current_version"]) == ("Nội dung mới. Thêm ý.", 2)
            # CRM gửi lại quyết định cũ: bị từ chối, không xuất bản.
            replay = await decide(first, "Câu trả lời cũ", version=1)
            assert (replay.status_code, replay.json()["detail"]["code"]) == (409, "review_outdated")
            callbacks = await asyncio.gather(*(decide(first, "Câu trả lời cũ", version=2) for _ in range(6)))
            assert all(r.json()["version"] == 3 for r in callbacks)
            assert (await decide(first, "ghi đè", version=2)).status_code == 409
            assert (await read(second)).json()[0]["answer"] == "Nội dung mới"
            assert (await read(first)).json()[0]["answer"] == "Câu trả lời cũ"
            restored = await client.post(f"{url}/status", headers=widget,
                                         json=dict(session_id=str(session), user_id="hieu"))
            assert len(restored.json()) == 4 and all("original" in row for row in restored.json())
            assert (await count("crm_reviews"), await count("verified_answers")) == (4, 2)
            async with factory() as db:
                assert await db.scalar(text("select turn_lease_until from chat_sessions")) is None
                assert await db.scalar(text("select count(*) from verified_answers where embedding is null")) == 0

            retriever = Retriever(Embedder(), DocChunkV2Repository(session_factory=factory))

            async def ask(question, tenant="qs_technology", models=("F86",)):
                request = _request(models=models)
                request.queries[0].query = question
                request.verified_tenant = tenant
                return (await retriever.search([request])).hits

            question = "Bảo trì F86 thế nào?"
            assert not await ask(question, tenant=None)
            assert not await ask(question, tenant="other")
            assert not await ask(question, models=("F54",))
            [hit] = await ask("  Bảo trì  F86 thế nào   ")
            assert hit.content == "Câu trả lời cũ" and hit.doc_version == "3" and hit.verified_key
            assert hit.verified_by == "expert" and hit.verified_at is not None
            # Vector đã ghi khi xuất bản: worker không còn việc.
            assert await embed_batch(factory, Embedder(), settings.embedding_model) == 0
            assert (await ask("Cách bảo trì F86?"))[0].verified_key == hit.verified_key
            assert not await ask("Cách bảo trì F86?", tenant=None)
            assert not await ask("Cách bảo trì F86?", models=("F54",))
            assert not await ask("Không bảo trì F86?")
            assert not await ask("Bảo trì F86 với CN3?")
            assert not await ask("Bảo trì F86 24V?")
            link = dict(chunk_id=hit.chunk_id, domain=hit.domain, verified_key=hit.verified_key,
                        doc_version=hit.doc_version, uses=[{"prompt_chars": 12}])
            a, b = [await seed(factory, session, chunks=[link]) for _ in range(2)]
            for item in (a, b):
                assert (await submit(item)).json()["status"] == "pending"
            racing = await asyncio.gather(decide(a, "Bản A", version=3), decide(b, "Bản B", version=3))
            assert sorted(r.json()["status"] for r in racing) == ["pending", "published"]
            [updated] = await ask(question)
            assert updated.doc_version == "4" and updated.chunk_id == hit.chunk_id
            assert updated.content == next(r.json()["answer"] for r in racing if r.json()["status"] == "published")
            [similar] = await ask("Cách bảo trì F86?")
            assert similar.content == updated.content
            # Câu do chuyên gia duyệt: nhân viên Sửa thì chuyển chuyên gia.
            linked = {**link, "doc_version": "4"}
            paraphrase = await seed(factory, session, question="Cách bảo trì F86?", chunks=[linked])
            owned = (await submit(paraphrase, "edit", proposed="Bản thứ ba")).json()
            assert (owned["status"], owned["reason"]) == ("pending", "expert_owned")
            assert (await decide(paraphrase, version=4)).json()["version"] == 5
            assert (await ask(question))[0].content == "Bản thứ ba"

            # Câu do nhân viên duyệt: bổ sung thì xuất bản, mâu thuẫn thì chuyển chuyên gia, trùng thì giữ.
            clean = "F86 có cần vệ sinh?"
            added = await seed(factory, session, question=clean)
            assert (await submit(added, "edit", proposed="Kiểm tra định kỳ. Vệ sinh quạt hằng tháng."
                                 )).json()["version"] == 2
            against = await seed(factory, session, question=clean)
            assert (await submit(against, "edit", proposed="Không cần kiểm tra định kỳ.")).json()["reason"] \
                == "contradiction"
            again = await seed(factory, session, question=clean, answer="Kiểm tra định kỳ. Vệ sinh quạt hằng tháng.")
            assert (await submit(again, "confirm")).json()["version"] == 2
            # Câu gần nghĩa cùng điều kiện gộp vào hàng đã có, không tạo hàng thứ hai.
            near = await seed(factory, session, question="Có cần vệ sinh F86?")
            assert (await submit(near, "confirm")).json()["version"] == 2
            assert await count("verified_answers") == 2
            # Khác điều kiện ("không") là câu khác: tạo hàng mới.
            negated = await seed(factory, session, question="F86 không cần vệ sinh?")
            assert (await submit(negated, "confirm")).json()["version"] == 1
            assert await count("verified_answers") == 3

            unsafe = await seed(factory, session, answer="Liên hệ example@domain.vn")
            assert (await submit(unsafe, "confirm")).status_code == 422
            assert (await submit(unsafe, "ask")).status_code == 422
            # Thu hồi nguồn sau duyệt: kiểm cả exact, semantic và lần đọc context thứ hai.
            async with factory.begin() as db:
                await db.execute(text("""
                    update verified_answers set sources=jsonb_build_array(jsonb_build_object(
                        'id', 123456, 'version','v1','hash','old')) where knowledge_key=:key
                """), {"key": updated.verified_key})
            assert not await ask(question)
            assert not await ask("Cách bảo trì F86?")
            assert not await DocChunkV2Repository(session_factory=factory).fetch_by_ids(
                [int(updated.chunk_id)], verified_tenant="qs_technology")

            # Vòng thật qua service và PostgreSQL, chỉ thay provider. Chạy câu kế trong lúc còn pending.
            another_session = uuid4()
            async with factory.begin() as db:
                db.add(ChatSession(id=another_session, principal_type="service", subject_id=WIDGET_INTEGRATION,
                                   tenant_id="qs_technology", acting_user_id="hieu", channel="crm"))
                await db.execute(text("""
                    insert into doc_chunks_v2(doc_id,doc_version,doc_title,doc_type,chunk_key,chunk_index,chunk_role,
                        chunk_type,domain,scopes,product_models,section_title,content,embed_text,embedding,embedding_model,
                        content_hash,audience,source,review_status)
                    values ('guide','1','manual','manual','a',0,'standalone','text','technical_docs',
                            array['installation'],array['F86'],'Lắp đặt','Chỉ dẫn gốc','Lắp đặt',
                            (array[0.0,0.0,1.0] || array_fill(0.0,array[1533]))::vector,'fake','hash1','public',
                            'manual','approved')
                """))
            prompts = []

            class Provider(ScriptedToolProvider):
                async def stream_chat(self, messages):
                    prompts.append(messages[-1]["content"])
                    yield "Câu trả lời [S1]"

            async def chat(q):
                provider = Provider(analysis_outputs=[analysis_output(sub_query(q, "guide.installation", ["F86"]))])
                service = ChatbotService(provider, TurnHistory(factory), execution_stage=ExecutionStage(retriever=retriever))
                inbound = make_inbound(q, session_id=another_session, channel=ChannelType.CRM)
                principal = make_service_principal("hieu", WIDGET_INTEGRATION)
                assert [part async for part in service.stream_reply(
                    inbound, principal, make_request_context(ChannelType.CRM))] == ["Câu trả lời [S1]"]
                return dict(history_id=inbound.message.message_id, session_id=str(another_session), user_id="hieu")

            q = "Hướng dẫn lắp đặt F86"
            actual = await chat(q)
            assert "Chỉ dẫn gốc" in prompts[-1]
            assert (await submit(actual)).json()["status"] == "pending"
            await chat("Vị trí lắp đặt F86")
            assert (await decide(actual, "Chỉ dẫn đã sửa")).json()["version"] == 1
            assert (await read(actual)).json()[0]["answer"] == "Chỉ dẫn đã sửa"
            await chat(q)
            assert "Chỉ dẫn đã sửa" in prompts[-1].split("<sources>")[-1]
            assert "Chỉ dẫn gốc" not in prompts[-1].split("<sources>")[-1]
            async with factory.begin() as db:
                await db.execute(text("update doc_chunks_v2 set content_hash='hash2',content='Tài liệu mới'"))
            revised = await chat(q)
            assert "Tài liệu mới" in prompts[-1] and "Chỉ dẫn đã sửa" not in prompts[-1]
            # Nguồn của câu chuyên gia duyệt đã đổi: Xác nhận của nhân viên cũng chuyển chuyên gia.
            stale_source = (await submit(revised, "confirm")).json()
            assert (stale_source["status"], stale_source["reason"]) == ("pending", "source_changed")
            assert (await decide(revised, "Bản theo tài liệu mới", version=1)).json()["version"] == 2
            [current] = await ask(q)
            assert current.content == "Bản theo tài liệu mới"

            # D-020: website dùng câu đã duyệt có nguồn public của cùng tenant, sau cờ riêng.
            web_session = uuid4()
            async with factory.begin() as db:
                db.add(ChatSession(id=web_session, principal_type="service", subject_id="qs_website",
                                   tenant_id="qs_technology", channel="website"))

            async def web(question):
                provider = Provider(analysis_outputs=[analysis_output(
                    sub_query(question, "guide.installation", ["F86"]))])
                service = ChatbotService(provider, TurnHistory(factory), execution_stage=ExecutionStage(retriever=retriever))
                inbound = make_inbound(question, session_id=web_session, channel=ChannelType.WEBSITE)
                principal = make_service_principal(None, "qs_website")
                assert [part async for part in service.stream_reply(
                    inbound, principal, make_request_context(ChannelType.WEBSITE))] == ["Câu trả lời [S1]"]
                return prompts[-1].split("<sources>")[-1]

            assert "Bản theo tài liệu mới" in await web(q)
            settings.crm_review_website_enabled = False
            assert "Bản theo tài liệu mới" not in await web(q)
            settings.crm_review_website_enabled = True
            async with factory.begin() as db:
                await db.execute(text("update verified_answers set internal_only=true where answer=:a"),
                                 {"a": "Bản theo tài liệu mới"})
            # Câu dựa trên tài liệu nội bộ không lên website: website quay về tài liệu public.
            sources = await web(q)
            assert "Bản theo tài liệu mới" not in sources and "Tài liệu mới" in sources

            # Hàng đợi chỉ còn yêu cầu dưới đây để kiểm thử lại khi CRM lỗi.
            async with factory.begin() as db:
                await db.execute(text("update crm_reviews set delivered_at=now() where status='pending'"))
            retry = await seed(factory, session, question="Tra cứu lại F86?")
            assert (await submit(retry)).json()["status"] == "pending"
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(503))) as crm:
                with pytest.raises(httpx.HTTPStatusError):
                    await deliver_one(factory, crm, "https://test/review")
                assert not await deliver_one(factory, crm, "https://test/review")
            async with factory.begin() as db:
                await db.execute(text("update crm_reviews set next_attempt_at=now() where status='pending'"))
            async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as crm:
                assert await deliver_one(factory, crm, "https://test/review")
            assert sent[-1]["request_id"] == retry["history_id"]
            for _ in range(2):
                assert (await decide(retry, decision="reject")).json()["status"] == "rejected"
            assert (await decide(retry)).status_code == 409

            if os.environ.get("QS_REVIEW_BENCH") == "1":
                await benchmark(factory, ask)


async def benchmark(factory, ask):
    """Cùng dữ liệu và cùng vector truy vấn, không tính mạng Internet hay suy luận model."""
    async with factory.begin() as db:
        await db.execute(text("""
            insert into doc_chunks_v2(doc_id,doc_version,doc_title,doc_type,chunk_key,chunk_index,chunk_role,
                chunk_type,domain,scopes,product_models,section_title,content,embed_text,embedding,embedding_model,
                content_hash,audience,source,review_status)
            select 'test','1','test','manual','doc'||i,i,'standalone','text','technical_docs',
                array['installation'],array['F86'],'title','text '||i,'test '||i,
                (array[1.0, i/500.0] || array_fill(0.0,array[1534]))::vector,'test',md5(i::text),
                'public','manual','approved' from generate_series(1,500) i
        """))
    previous = 0
    for size in (100, 1000, 5000):
        async with factory.begin() as db:
            await db.execute(text("""
                insert into verified_answers(tenant_id,knowledge_key,version,review_id,question,answer,
                    product_models,domain,internal_only,sources,embedding,embedding_model)
                select 'qs_technology', md5(i::text),1,(select history_id from crm_reviews limit 1),
                    'synthetic '||i,'sample',array['F86'],'technical_docs',false,'[]',
                    (array[0.1,1.0,i/5000.0] || array_fill(0.0,array[1533]))::vector, :model
                from generate_series(cast(:start as int),cast(:size as int)) i
            """), dict(start=previous + 1, size=size, model=settings.embedding_model))
            await db.execute(text("analyze verified_answers"))
            storage = await db.scalar(text("select pg_total_relation_size('verified_answers')"))
        previous = size
        for path, tenant, query in [("docs", None, "Cách bảo trì F86?"),
                                    ("mixed", "qs_technology", "Cách bảo trì F86?"),
                                    ("exact", "qs_technology", "F86 có cần vệ sinh?")]:
            samples = []
            for _ in range(33):
                start = perf_counter()
                hits = await ask(query, tenant=tenant)
                samples.append((perf_counter() - start) * 1000)
                assert hits and bool(hits[0].verified_key) == (path == "exact")
            samples = sorted(samples[3:])
            print(f"rows={size} storage={storage} {path} p50={median(samples):.2f} p95={samples[28]:.2f} ms")
