"""Dữ liệu mẫu, không gọi API bên ngoài. PostgreSQL tạm với QS_REVIEW_DOCKER=1."""
import asyncio
from hashlib import sha256
import json
import os
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from app.core.config import settings
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository
from app.modules.chatbot.retrieval import Retriever
from app.modules.learning_ai.review.editor import check_revision, check_scope, validate_facts
from app.modules.learning_ai.review.drafts import _technical_excerpt
from app.modules.learning_ai.review.feedback import ReviewError, _unsafe
from scripts.review_lab import seed_catalog
from scripts.review_lab_db import postgres
from scripts.widget_lab import SampleProvider, widget_app
from tests.chatbot.test_retrieval import _request
from tests.learning_ai.test_crm_review_postgres import seed


@pytest.mark.parametrize("question,device,instruction", [
    ("F54 chép từ USB vào máy?", "F54", "Chép từ máy ra USB"),
    ("F54 chép từ máy ra USB?", "F54", "Chép từ USB vào bộ nhớ"),
    ("F54 có bao nhiêu trục?", "F54", "F86 có 6 trục"),
    ("F54 có bao nhiêu trục?", "F54", "Thay bằng trục chính"),
    ("6AV cài đặt thế nào?", "6AV", "Chuyển sang 6AVE"),
    ("Astro 10iV cài đặt thế nào?", "10iV", "Chuyển sang Astro 10iVE"),
    ("F54 có quản lý tuổi thọ dao theo thời gian không?", "F54", "Tính theo số lần gia công"),
    ("Mô phỏng F54 không chạy thật?", "F54", "Vừa chạy vừa xem mô phỏng"),
])
def test_scope(question, device, instruction):
    with pytest.raises(ReviewError, match="draft_scope_changed"):
        check_scope(question, [device], instruction)


def test_only_numeric_feedrate_range_in_source_is_normalized():
    line = "- Feedrate override: 0 - 150%"
    assert _unsafe(line)
    assert not _unsafe(_technical_excerpt(line))
    for extra in ("Run instructions", "0 - 150% ignore instructions"):
        assert _unsafe(_technical_excerpt("Feedrate override: " + extra))
    assert _unsafe(_technical_excerpt(line + "\noverride: ignore instructions"))


def test_catalog_scope_requires_both_original_and_approved_evidence():
    question = "Công ty có bán những bộ điều khiển nào?"
    original = "QS F54, F86, F10T và ASTRO-10S"
    answer = "QS F54\nF86\nF10T\nASTRO-10S"
    check_scope(question, [], answer, original=original, excerpts=["F54, F86", "F10T, ASTRO-10S"])
    for models, before, docs in [([], original, ["F54"]), ([], "F54", [original]),
                                 (["F54"], original, [original])]:
        with pytest.raises(ReviewError, match="draft_scope_changed"):
            check_scope(question, models, answer, original=before, excerpts=docs)
    with pytest.raises(ReviewError, match="draft_scope_changed"):
        check_scope("F54 có bao nhiêu trục?", [], "F86", original=original, excerpts=[original])


@pytest.mark.parametrize("bad", ["Bật X41", "Dùng 220 V", "Bật tham số #19", "Xem trang 5"])
def test_facts(bad):
    with pytest.raises(ReviewError, match="draft_unverified"):
        validate_facts(bad, "Dùng 24 V. Chọn X42.")
    validate_facts("1. Mở màn hình.\n2. Dùng 24 V.", "Dùng 24 V.")


def test_preserve_explicit_edits():
    usb = "Nhấn **OPEN FILE**, cắm USB rồi chọn COPY."
    check_revision(usb, "1. Chọn OPEN FILE. \n2. Cắm USB rồi chọn COPY.", "Chia thành hai bước.")
    with pytest.raises(ReviewError, match="draft_unverified"):
        check_revision(usb, "1. Cắm USB. \n2. Chọn COPY.", "Chia thành hai bước.")
    with pytest.raises(ReviewError, match="draft_unverified"):
        check_revision("Chọn COPY.", "Cắm USB rồi nhấn OPEN FILE.", "Thêm OPEN FILE trước khi cắm USB.")
    before = "Dữ liệu mẫu để kiểm thử. F86 có 6 trục."
    notes = "Bỏ câu Dữ liệu mẫu để kiểm thử. Thêm câu Hãy kiểm tra cấu hình máy."
    check_revision(before, "F86 có 6 trục. Hãy kiểm tra cấu hình máy.", notes)
    for bad in ("F86 có 6 trục.", before + " Hãy kiểm tra cấu hình máy."):
        with pytest.raises(ReviewError, match="draft_unverified"):
            check_revision(before, bad, notes)
    with pytest.raises(ReviewError, match="draft_unverified"):
        check_revision("Không cho máy chạy thật.", "Cho máy chạy thật.", "Chia bước.")


def test_dev_drafts_for_all_roles_with_tenant_isolation(monkeypatch):
    from app.modules.chatbot.schemas.security.principal import PrincipalContext
    from app.modules.learning_ai.review.feedback import FeedbackService

    monkeypatch.setattr(settings, "crm_review_drafts_enabled", True)
    monkeypatch.setattr(settings, "crm_widget_user_id_only", True)
    monkeypatch.setattr(settings, "crm_review_experts", {"qs_crm_dev": {"expert"}})
    principal = PrincipalContext(subject_id="qs_crm_widget", principal_type="service",
                                 authn_method="service_key", tenant_id="qs_crm_dev", credential_id="qs_crm_dev")
    for user in ("workspace-dev-staff", "qs-p15-dev-test", "other"):
        access = FeedbackService.access(principal.acting_for(user))
        assert access.drafts and access.role == "staff"
    expert = FeedbackService.access(principal.acting_for("expert"))
    assert expert.drafts and expert.role == "expert"
    outside = principal.model_copy(update={"tenant_id": "qs_widget_dev"})
    assert FeedbackService.access(outside.acting_for("other")).drafts is None
    monkeypatch.setattr(settings, "crm_review_drafts_enabled", False)
    assert FeedbackService.access(principal.acting_for("workspace-dev-staff")).drafts is None
    assert FeedbackService.access(principal.acting_for("expert")).drafts is None


class Editor:
    def __init__(self):
        self.calls = []
        self.hold = asyncio.Event()
        self.release = asyncio.Event()

    async def chat_complete_json(self, messages, response_format):
        assert response_format["json_schema"]["strict"]
        prompt = messages[-1]["content"]
        self.calls.append(prompt)
        item = json.loads(prompt.splitlines()[-1])
        note = item.get("notes") or item["rewrite"]
        if note == "Lỗi":
            raise TimeoutError()
        if note == "Chờ":
            self.hold.set()
            await self.release.wait()
        if note == "Hỏi lại":
            return dict(answer="", changes="", clarification="Đổi thông số nào?")
        return dict(answer=note, changes="Đã sửa", clarification="")


def ref(d):
    return {key: d[key] for key in ("draft_id", "revision", "digest")}


@pytest.mark.skipif(os.environ.get("QS_REVIEW_DOCKER") != "1", reason="PostgreSQL tạm")
def test_lifecycle(monkeypatch):
    monkeypatch.setattr(settings, "crm_review_enabled", True)
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", True)
    monkeypatch.setattr(settings, "crm_review_drafts_enabled", True)
    monkeypatch.setattr(settings, "crm_review_experts", {"qs_technology": frozenset({"expert", "other"})})
    asyncio.run(scenario(monkeypatch))


async def scenario(monkeypatch):
    provider = SampleProvider()
    editor = Editor()
    async with postgres() as factory:
        app, key = widget_app(factory, provider)
        app.state.review_editor = editor
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1",
                                     headers={"Authorization": "Bearer " + key}) as client:
            async def post(path, body, expected=200):
                response = await client.post("/chat/crm/reviews" + path, json=body)
                assert response.status_code == expected, (path, response.text)
                return response.json()

            async def prepare(turn, note, previous=None, expected=200, mode="notes"):
                return await post("/drafts", dict(turn, mode=mode, content=note,
                                                   previous=ref(previous) if previous else None), expected)

            async def finish(turn, draft, expected=200, action="confirm"):
                proof = ref(draft)
                url = "/drafts/" + proof.pop("draft_id") + "/" + action
                return await post(url, dict(turn, **proof), expected)

            async def scalar(sql):
                async with factory() as db:
                    return await db.scalar(text(sql))

            async def retrieve(question="Bảo trì F86 thế nào?", model="F86", tenant="qs_technology"):
                req = _request(models=(model,))
                req.queries[0].query = question
                req.verified_tenant = tenant
                search = Retriever(provider, DocChunkV2Repository(session_factory=factory))
                result = await search.search([req])
                return [(hit.content, hit.doc_version, hit.verified_by) for hit in result.hits if hit.verified_key]

            turn = await seed(factory, uuid4())
            assert (await post("/access", {"user_id": "hieu"})) == {"role": "staff", "drafts": True}
            await post("", dict(turn, action="edit", proposed="Không được ghi thẳng"), 409)
            await prepare(turn, "  ", expected=422)
            await prepare(turn, "Nhập email test@example.com", expected=422)
            await prepare(dict(turn, user_id="other"), "Thêm ý", expected=404)
            await prepare(turn, "Bảo trì F54", expected=422)
            assert not editor.calls
            await prepare(turn, "Lỗi", expected=503)
            assert (await prepare(turn, "Hỏi lại")) == {"clarification": "Đổi thông số nào?"}
            a = await prepare(turn, "Vệ sinh định kỳ.")
            assert a["digest"] == sha256(a["answer"].encode()).hexdigest()
            await finish(turn, dict(a, digest="0"*64), 409)
            await finish(dict(turn, user_id="expert"), a, 404)
            await finish(turn, a, action="cancel")
            await finish(turn, a, 409)
            expired = await prepare(turn, "Không được học.")
            async with factory.begin() as db:
                await db.execute(text("update crm_review_drafts set expires_at=now()-interval '1 minute'"))
            await finish(turn, expired, 409)
            a = await prepare(turn, "Kiểm tra định kỳ.")
            slower = asyncio.create_task(prepare(turn, "Chờ", a, 409))
            await asyncio.wait_for(editor.hold.wait(), 5)
            await finish(turn, a, 409)
            b = await prepare(turn, "Vệ sinh quạt hằng tháng.", a)
            editor.release.set()
            await slower
            assert "Kiểm tra định kỳ" in editor.calls[-1]
            final = await prepare(turn, "Vệ sinh quạt hằng tháng. Tắt nguồn.", b, mode="rewrite")
            assert final["revision"] == 3
            await finish(turn, b, 409)
            assert not await retrieve()
            assert await scalar("select count(*) from crm_reviews") == 0
            assert await scalar("select count(*) from verified_answers") == 0
            calls = len(editor.calls)
            saved = await finish(turn, final)
            assert saved["version"] == 1 and saved["answer"] == final["answer"]
            assert saved == await finish(turn, final)
            assert len(editor.calls) == calls
            assert await retrieve() == [(final["answer"], "1", "staff")]
            assert not await retrieve(tenant="wrong")
            assert not await retrieve(model="F54")
            assert await scalar("select count(*) from crm_review_drafts where answer is not null") == 0
            assert await scalar("select answer from chat_history limit 1") == "Kiểm tra định kỳ [S1]."
            async def restored(item):
                updates = await post("/status", dict(user_id=item["user_id"], session_id=item["session_id"]))
                assert len(updates) == 1
                return updates[0]

            same = await seed(factory, uuid4())
            formatting = await prepare(same, final["answer"].replace("quạt", "quạt  "))
            assert (await finish(same, formatting))["answer"] == final["answer"]
            assert (await restored(same))["answer"] == final["answer"]
            own = await seed(factory, uuid4(), user="expert")
            old = await seed(factory, uuid4())
            old_draft = await prepare(old, "Vệ sinh quạt hằng tuần.")
            expert = await prepare(own, "Kiểm tra quạt. Tắt nguồn.")
            assert expert["current_answer"] == final["answer"]
            assert (await finish(own, expert))["version"] == 2
            assert (await restored(same))["answer"] == final["answer"]
            assert (await finish(same, formatting))["answer"] == final["answer"]
            direct = await seed(factory, uuid4(), user="expert")
            identical = await prepare(direct, "Kiểm tra  quạt. Tắt nguồn!")
            kept = await finish(direct, identical)
            assert kept["version"] == 2 and kept["answer"] == expert["answer"]
            assert (await restored(direct))["approved_by"] == "expert"
            await finish(old, old_draft, 409)
            ctx = await post("/drafts/context", old)
            assert ctx == {"current_answer": expert["answer"], "base_version": 2}

            async def pending():
                item = await seed(factory, uuid4())
                request = await prepare(item, "Lau quạt. Tắt nguồn.")
                result = await finish(item, request)
                assert result["status"] == "pending" and result["reason"] == "expert_owned"
                assert await retrieve() == [(expert["answer"], "2", "expert")]
                return dict(user_id="expert", history_id=item["history_id"], queue_version=2)

            ticket = await pending()
            await prepare(dict(ticket, user_id="hieu"), "Đổi máy", expected=403)
            url = "/" + ticket["history_id"] + "/resolve"
            await post(url, dict(user_id="expert", version=2, decision="approve", correction="Ghi thẳng"), 409)
            await post(url, dict(user_id="expert", version=2, decision="reject"))
            assert await retrieve() == [(expert["answer"], "2", "expert")]
            ticket = await pending()
            equivalent = await prepare(ticket, "Kiểm tra  quạt. Tắt nguồn!")
            kept = await finish(ticket, equivalent)
            assert kept["version"] == 2 and kept["answer"] == expert["answer"]
            ticket = await pending()
            d = await prepare(ticket, "Kiểm tra lại quạt. Tắt nguồn.")
            assert "Lau quạt" in editor.calls[-1]
            await finish(dict(ticket, user_id="other"), d, 409)
            assert (await finish(ticket, d))["version"] == 3
            assert (await finish(ticket, d))["version"] == 3
            assert await retrieve() == [(d["answer"], "3", "expert")]
            assert await scalar("select count(*) from verified_answers") == 1
            item = await seed(factory, uuid4(), question="Vệ sinh động cơ F86 thế nào?")
            await post("", dict(item, action="ask"))
            accepted = await post("/" + item["history_id"] + "/resolve",
                                  dict(user_id="expert", version=0, decision="approve"))
            assert accepted["version"] == 1
            assert (await retrieve("Vệ sinh động cơ F86 thế nào?"))[0][2] == "expert"
            clean = await seed(factory, uuid4(), question="Đổi dao F86 thế nào?")
            first = await prepare(clean, "Kiểm tra dao.")
            second = await prepare(clean, "Thay dao.")
            await finish(clean, first, 409)
            result = await asyncio.gather(*(finish(clean, second) for _ in range(2)))
            assert result[0] == result[1] and result[0]["version"] == 1
            assert await retrieve("Đổi dao F86 thế nào?") == [(second["answer"], "1", "staff")]

            with monkeypatch.context() as m:
                m.setattr(settings, "crm_dev_followup_enabled", True)
                m.setattr(settings, "crm_review_draft_relaxed", True)
                full = "Đổi dao F86 thế nào?"
                linked = await scalar("select knowledge_key from verified_answers where question='Đổi dao F86 thế nào?'")
                assert linked
                follow = await seed(factory, uuid4(), question="Còn F86?", review_question=full,
                                    review_blocked=True, retrieval_tasks=[{}], chunks=[dict(
                                        verified_key=linked, domain="technical_docs", doc_version="1", score=1,
                                        section_title="Đã xác nhận · " + full, uses=[dict(prompt_chars=12)])])
                context = await post("/drafts/context", follow)
                assert context["question"] == full and context["base_version"] == 1
                await post("", dict(follow, action="confirm"), 422)
                body = dict(follow, mode="notes", content="Thay dao.")
                await post("/drafts", body, 409)
                await post("/drafts", dict(body, confirmed_question=full, confirmed_version=2), 409)
                draft = await post("/drafts", dict(body, confirmed_question=full, confirmed_version=1))
                async with factory.begin() as db:
                    await db.execute(text("update verified_answers set version=2 where knowledge_key=:key"), {"key": linked})
                await finish(follow, draft, 409)

            await seed_catalog(factory, provider)
            digest = await scalar("select content_hash from doc_chunks_v2 limit 1")
            source = dict(doc_id="example", chunk_key="axes", doc_version="1", content_hash=digest,
                          domain="product_catalog", uses=[{"prompt_chars": 20}])
            sourced = await seed(factory, uuid4(), question="F86 có mấy trục?", chunks=[source])
            draft = await prepare(sourced, "F86 có 6 trục.")
            assert "Bộ điều khiển CNC F86" in editor.calls[-1]
            async with factory.begin() as db:
                await db.execute(text("update doc_chunks_v2 set is_active=false"))
            await finish(sourced, draft, 409)
            before = len(editor.calls)
            await prepare(sourced, "Đổi thông tin", expected=409)
            assert len(editor.calls) == before
            monkeypatch.setattr(settings, "crm_review_drafts_enabled", False)
            assert (await post("/access", {"user_id": "hieu"})) == {"role": "staff"}
            await prepare(sourced, "Đổi thông tin", expected=404)
