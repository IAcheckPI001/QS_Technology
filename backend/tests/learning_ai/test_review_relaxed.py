"""CRM_REVIEW_DRAFT_RELAXED (Toma 2026-12-18): bộ kiểm nháp thành cảnh báo, lệch phiên bản đi tiếp trên bản mới.

Phần PostgreSQL chạy với QS_REVIEW_DOCKER=1 như test_review_drafts.
"""
import asyncio
import os
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from app.core.config import settings
from app.modules.learning_ai.repositories.drafts import _ttl_minutes
from app.modules.learning_ai.review import editor
from app.modules.learning_ai.review.drafts import _guard
from app.modules.learning_ai.review.feedback import ReviewError
from scripts.review_lab_db import postgres
from scripts.widget_lab import SampleProvider, widget_app
from tests.learning_ai.test_crm_review_postgres import seed
from tests.learning_ai.test_review_drafts import Editor, ref


def _scope_error(*_):
    raise ReviewError(422, "draft_scope_changed")


def _unverified(*_):
    raise ReviewError(422, "draft_unverified")


def _unsafe(*_):
    raise ReviewError(422, "unsafe_knowledge")


def test_guards_warn_only_when_relaxed(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", True)
    warnings: list[str] = []
    for check in (_scope_error, _unverified, _unverified):
        _guard(warnings, check)
    assert warnings == ["scope_changed", "unverified"]
    # Dữ liệu nhạy cảm vẫn chặn.
    with pytest.raises(ReviewError, match="unsafe_knowledge"):
        _guard(warnings, _unsafe)
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", False)
    with pytest.raises(ReviewError, match="draft_scope_changed"):
        _guard([], _scope_error)


def test_draft_ttl(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", False)
    assert _ttl_minutes() == 30
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", True)
    assert _ttl_minutes() == 7 * 24 * 60


class _Reply:
    def __init__(self, reply):
        self.reply = reply

    async def chat_complete_json(self, messages, response_format):
        return self.reply


def test_compose_without_changes_summary(monkeypatch):
    data = {"question": "q", "models": [], "domain": "technical_docs", "original": "a", "notes": "n"}
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", True)
    out = asyncio.run(editor.compose(_Reply(dict(answer="Bản mới", changes="", clarification="")), data))
    assert out.answer == "Bản mới"
    with pytest.raises(ReviewError, match="draft_provider_unavailable"):
        asyncio.run(editor.compose(_Reply(dict(answer="", changes="", clarification="")), data))
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", False)
    with pytest.raises(ReviewError, match="draft_unverified"):
        asyncio.run(editor.compose(_Reply(dict(answer="Bản mới", changes="", clarification="")), data))


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="PostgreSQL tạm")
def test_relaxed_lifecycle(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", True)
    monkeypatch.setattr(settings, "crm_review_drafts_enabled", True)
    monkeypatch.setattr(settings, "crm_review_draft_relaxed", True)
    monkeypatch.setattr(settings, "crm_review_experts", {"qs_technology": frozenset({"expert"})})
    asyncio.run(_relaxed())


async def _relaxed():
    async with postgres() as factory:
        app, key = widget_app(factory, SampleProvider())
        app.state.review_editor = Editor()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1",
                                     headers={"Authorization": "Bearer " + key}) as client:
            async def post(path, body, expected=200):
                response = await client.post("/chat/crm/reviews" + path, json=body)
                assert response.status_code == expected, (path, response.text)
                return response.json()

            async def prepare(turn, note, previous=None):
                return await post("/drafts", dict(turn, mode="notes", content=note,
                                                   previous=ref(previous) if previous else None))

            async def finish(turn, draft, expected=200):
                proof = ref(draft)
                return await post("/drafts/" + proof.pop("draft_id") + "/confirm", dict(turn, **proof), expected)

            # 1. Góp ý đổi thiết bị: trước là 422 draft_scope_changed, nay có nháp kèm cảnh báo.
            turn = await seed(factory, uuid4())
            moved = await prepare(turn, "Bảo trì F54")
            assert moved["warnings"] == ["scope_changed"]
            async with factory() as db:
                left = await db.scalar(text("select expires_at - now() from crm_review_drafts limit 1"))
            assert left.days >= 6

            # 2. Hai nháp cùng ý: nháp thứ hai mở ở v0, nháp đầu xuất bản v1. Trước là 409, nay đi tiếp trên v1.
            first, second = await seed(factory, uuid4()), await seed(factory, uuid4())
            a = await prepare(first, "Vệ sinh định kỳ.")
            b = await prepare(second, "Vệ sinh định kỳ. Tắt nguồn trước.")
            assert b["base_version"] == 0 and b["warnings"] == []
            assert (await finish(first, a))["version"] == 1
            result = await finish(second, b)
            assert result["status"] == "published" and result["version"] == 2

            # 3. Phiếu chờ chuyên gia: bản được nâng trong lúc chuyên gia soạn vẫn duyệt được.
            ask = await seed(factory, uuid4())
            await post("", dict(ask, action="ask"))
            ticket = dict(user_id="expert", history_id=ask["history_id"], queue_version=2)
            expert = await prepare(ticket, "Vệ sinh định kỳ. Tắt nguồn trước. Lau quạt.")
            third = await seed(factory, uuid4())
            c = await prepare(third, "Vệ sinh định kỳ. Tắt nguồn trước. Kiểm tra quạt.")
            assert (await finish(third, c))["version"] == 3
            approved = await finish(ticket, expert)
            assert approved["status"] == "published" and approved["version"] == 4

            # 4. Nháp hết hạn thật (đã xóa) vẫn báo, vì không còn nội dung để lưu.
            gone = await seed(factory, uuid4())
            d = await prepare(gone, "Kiểm tra quạt.")
            async with factory.begin() as db:
                await db.execute(text("update crm_review_drafts set expires_at=now()-interval '1 minute'"))
            await finish(gone, d, 409)
