"""P1.4.7. Mẫu khép kín, lấy đúng bản duyệt và không sửa nhầm khi đổi điều kiện."""
import asyncio
import os
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from app.core.config import settings
from app.modules.chatbot.retrieval.review_lookup import matches_review
from app.modules.chatbot.retrieval.review_paraphrase import allow_expansion, changed_scope, task
from app.modules.chatbot.services.crm_widget import REVIEWER_ID
from scripts.review_lab import create_lab, seed_catalog
from scripts.review_lab_db import postgres
from tests.chatbot.agent_fakes import ScriptedToolProvider, analysis_output, sub_query
from tests.chatbot.test_chat_routes import _events
from tests.learning_ai.builders import reviewing
from tests.learning_ai.test_privacy_pipeline import _pipeline


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", True)
    monkeypatch.setattr(settings, "crm_review_paraphrase_enabled", True)
    monkeypatch.setattr(settings, "crm_review_similarity", 0.95)
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", True)


FIRST = "F86 có màn hình cảm ứng không?"
OTHER = "Màn hình của F86 có cảm ứng không?"
DIFFERENT = "Màn hình F86 có hỗ trợ cảm ứng đa điểm không?"


def test_requires_opt_in_and_original_as_well_as_rewrite(enabled, monkeypatch):
    assert type(settings).model_fields["crm_review_paraphrase_enabled"].default is False
    assert allow_expansion(FIRST, OTHER, ["F86"])
    assert not allow_expansion(DIFFERENT, OTHER, ["F86"])
    assert changed_scope(DIFFERENT, FIRST, ["F86"])
    for models in ([], ["F54"], ["F86", "F10T"]):
        assert not allow_expansion(FIRST, FIRST, models)
    for flag in ("crm_review_semantic_key_enabled", "crm_review_paraphrase_enabled"):
        monkeypatch.setattr(settings, flag, False)
        assert not allow_expansion(FIRST, OTHER, ["F86"])
        assert not changed_scope(DIFFERENT, FIRST, ["F86"])
        monkeypatch.setattr(settings, flag, True)


@pytest.mark.parametrize("first,second", [
    (FIRST, OTHER),
    ("F86 có kích thước bao nhiêu?", "Kích thước tổng thể của F86 là bao nhiêu ạ?"),
    ("F86 hỗ trợ RTCP không?", "Bộ F86 có tính năng RTCP không?"),
    ("F86 chép tệp từ USB vào bộ nhớ máy?", "Làm sao copy chương trình từ USB vào bộ nhớ F86?"),
    ("F86 bù mòn dao trục Z tính đường kính hay bán kính?",
     "Trên F86 bù mòn dao theo Z tính theo bán kính hay đường kính?"),
])
def test_same_task_requires_both_floor_and_scope(enabled, first, second):
    assert allow_expansion(first, second, ["F86"])
    for left, right in [(first, second), (second, first)]:
        assert matches_review(left, right, models=["F86"], similarity=0.72, expand=True)
        assert not matches_review(left, right, models=["F86"], similarity=0.69, expand=True)
        assert not matches_review(left, right, models=["F86"], similarity=0.72, expand=False)


@pytest.mark.parametrize("first,second", [
    (FIRST, DIFFERENT), (FIRST, FIRST + " Còn F54?"),
    (FIRST, "F86 không có màn hình cảm ứng đúng không?"),
    ("F86 kích thước bao nhiêu?", "F86 kích thước lỗ khoét bao nhiêu?"),
    ("F86 hỗ trợ RTCP không?", "F86 hỗ trợ TCP không?"),
    ("F86 có hỗ trợ truyền thông không?", "F86 có hỗ trợ truyền thông qua Ethernet không?"),
    ("F86 điện áp cấp nguồn bao nhiêu?", "F86 điện áp cấp nguồn cho cảm biến bao nhiêu?"),
    ("F86 có quản lý tuổi thọ dao không?", "F86 có quản lý tuổi thọ dao theo thời gian không?"),
    ("F86 bù mòn dao trục X tính đường kính hay bán kính?",
     "F86 bù mòn dao trục Y tính đường kính hay bán kính?"),
    ("F86 chép file từ USB vào bộ nhớ máy?", "F86 chép file từ bộ nhớ máy vào USB?"),
    ("F86 xem mô phỏng chương trình mà không chạy máy thật?",
     "F86 xem mô phỏng chương trình và chạy máy thật?"),
    ("F86 tìm chân phản hồi đạt tốc độ, không hỏi chân điều tốc",
     "F86 tìm chân điều tốc, không hỏi chân phản hồi đạt tốc độ"),
])
def test_refuse_even_identical_vectors(enabled, first, second):
    assert task(first, ["F86"])
    assert not allow_expansion(first, second, ["F86"])
    for a, b in [(first, second), (second, first)]:
        assert not matches_review(a, b, models=["F86"], similarity=1.0, expand=True)


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="opt-in disposable pgvector")
@pytest.mark.parametrize(("preserve", "conditions"), [(False, False), (True, False), (True, True)])
def test_crm_feedback_after_rephrasing(enabled, monkeypatch, preserve, conditions):
    monkeypatch.setattr(settings, "crm_review_conditions_enabled", conditions)
    monkeypatch.setattr(settings, "crm_review_preserve_query_enabled", preserve)
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_experts", {})
    asyncio.run(run_lab(monkeypatch))


async def run_lab(monkeypatch):
    prompts = []
    corrected, revised = "Bản duyệt về cảm ứng.", "Chuyên gia xác nhận thông tin màn hình."

    class Provider(ScriptedToolProvider):
        async def embed(self, texts):
            return [([0.8, 0.6] if q == OTHER else [1.0, 0.0]) + [0.0] * 1534 for q in texts]

        async def stream_chat(self, messages):
            prompts.append(messages[-1]["content"])
            yield "Phản hồi thử"

    # Khi bật P1.4.8, chỉ lượt tắt paraphrase và hai câu đa điểm cần model.
    analyses = ([OTHER, DIFFERENT, FIRST] if settings.crm_review_preserve_query_enabled
                else [FIRST, OTHER, OTHER, DIFFERENT, FIRST, OTHER, FIRST, OTHER])
    if settings.crm_review_conditions_enabled:
        analyses = [OTHER, FIRST]
    provider = Provider(analysis_outputs=[
        analysis_output(sub_query(q, "lookup.product_info", ["F86"])) for q in analyses])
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
                return dict(session_id=done["session_id"], history_id=done["history_id"], user_id="staff")

            ticket = await ask(FIRST)
            result = await client.post(root, json=dict(ticket, action="edit", proposed=corrected))
            assert result.json()["version"] == 1, result.text
            monkeypatch.setattr(settings, "crm_review_paraphrase_enabled", False)
            await ask(OTHER)
            assert corrected not in prompts[-1]
            monkeypatch.setattr(settings, "crm_review_paraphrase_enabled", True)
            repeat = await ask(OTHER)
            assert corrected in prompts[-1]
            await ask(DIFFERENT)
            assert corrected not in prompts[-1]
            # Phân tích làm rơi điều kiện, kể cả trùng chính xác câu được duyệt.
            lost = await ask("F86 có hỗ trợ cảm ứng đa điểm qua USB không?"
                             if settings.crm_review_conditions_enabled else DIFFERENT)
            assert corrected not in prompts[-1]
            assert (await client.post(root, json=dict(lost, action="ask"))).status_code == 422
            pending = await client.post(root, json=dict(repeat, action="ask"))
            assert pending.json()["status"] == "pending", pending.text
            result = await client.post(f'{root}/{repeat["history_id"]}/decision', json=dict(
                reviewer_id=REVIEWER_ID, correction=revised, decision="approve", version=1))
            assert result.json()["version"] == 2, result.text
            for question in (OTHER, FIRST):
                await ask(question)
                assert revised in prompts[-1] and corrected not in prompts[-1]
            async with factory.begin() as db:
                assert await db.scalar(text("select count(*) from verified_answers")) == 1
                assert await db.scalar(text("select count(*) from crm_review_lookups")) == 1
                await db.execute(text("update doc_chunks_v2 set content_hash=repeat('b',64)"))
            await ask(OTHER)
            assert revised not in prompts[-1]
            assert len(provider.analysis_messages) == len(analyses)
