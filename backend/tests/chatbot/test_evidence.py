"""A/B trên cùng ứng viên. Không cần API, xác nhận cả phần thực vào prompt."""
import asyncio

import pytest

from app.core.config import settings
from app.modules.chatbot.retrieval.evidence import evidence_gaps, rerank
from app.modules.chatbot.retrieval.review_lookup import can_match_near
from app.modules.chatbot.stages.answer_composer import AnswerComposer
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from tests.chatbot.test_retrieval import (
    FakeRepository, _analysis, _match, _request, _retriever, _state, _sub_query,
)


def review(number, question, exact=False):
    return _match(number, fused=0.001, vector=0.99).model_copy(update={
        "verified_key": f"key-{number}", "verified_question": question, "verified_exact": exact,
        "content": "Bản sửa đã xác nhận", "verified_by": "expert",
    })


class Repository(FakeRepository):
    async def fetch_by_ids(self, ids, audiences, *, verified_tenant=None):
        assert verified_tenant in ("lab", None)
        return await super().fetch_by_ids(ids, audiences)


def search(monkeypatch, enabled, matches, question, revoked=(), *, semantic=True):
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", enabled)
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", semantic)
    request = _request()
    request.queries[0].query = question
    request.verified_tenant = "lab"
    repo = Repository({("technical_docs", ("installation",), ("F86",)): matches}, revoked=revoked)
    result = asyncio.run(_retriever(repo).search([request]))
    assert len(repo.calls) == 1 and len(repo.fetch_audiences) == 1
    return result.hits


def test_opt_in_rerank_preserves_limits_and_raw_scores(monkeypatch):
    rows = [_match(i) for i in range(1, 9)]
    rows[-1].content = "CN3 - power supply"
    question = "Nguồn cấp F86 ở CN3?"
    assert type(settings).model_fields["retrieval_evidence_enabled"].default is False
    a = search(monkeypatch, False, rows, question)
    b = search(monkeypatch, True, rows, question)
    assert len(a) == len(b) == 5
    assert all(h.chunk_id != "8" for h in a)
    assert b[0].chunk_id == "8" and b[0].score == rows[-1].fused_score
    assert all(h.chunk_id != "8" for h in search(monkeypatch, True, rows, question, revoked=[8]))
    rows[-1].vector_score = 0.1
    assert all(h.chunk_id != "8" for h in search(monkeypatch, True, rows, question))


def test_protect_valid_review_below_cutoff_but_never_force_ambiguity(monkeypatch):
    question = "F86 có màn hình cảm ứng không?"
    items = [_match(i) for i in range(1, 9)] + [review(20, "Màn hình F86 có cảm ứng không?")]
    assert not any(h.verified_key for h in search(monkeypatch, False, items, question))
    assert not any(h.verified_key for h in search(monkeypatch, True, items, question, semantic=False))
    assert search(monkeypatch, True, items, question)[0].verified_key == "key-20"
    assert not any(h.verified_key for h in search(monkeypatch, True, items, question, revoked=[20]))
    assert not any(h.verified_key for h in search(monkeypatch, True, items, "Bàn phím F86 có cảm ứng không?"))
    items.append(review(21, question))
    assert not any(h.verified_key for h in search(monkeypatch, True, items, question))


def test_exact_before_near_and_no_random_winner_across_targets():
    first, second = review(1, "q1", True), review(2, "q2")
    assert rerank([second, first], "q", []) == [first]
    second.verified_exact = True
    assert rerank([first, second], "q", []) == []


@pytest.mark.parametrize("q,other", [
    ("Kích thước F86?", "Kích thước màn hình F86?"),
    ("F54 có hỗ trợ RTCP?", "F54 có hỗ trợ TCP?"),
    ("F10T có vòng kín?", "F10T có vòng hở?"),
    ("F54 có cảm ứng không?", "F54 có màn hình cảm ứng không?"),
])
def test_subject_filter_is_symmetric_and_opt_in(monkeypatch, q, other):
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", False)
    assert can_match_near(q, other, strict=True)
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", True)
    assert not can_match_near(q, other, strict=True)
    assert not can_match_near(other, q, strict=True)
    assert can_match_near(q, other, strict=False)


def test_only_compare_same_label_for_single_model():
    rows = [{"content": "Max. Spindle: 1\nMax. Spindle Simultaneous Control: 2"}]
    assert not evidence_gaps("F54 có mấy trục chính?", ["F54"], rows)
    rows.append({"content": "Max Spindle: 2", "verified": True})
    assert "conflicting_counts" in evidence_gaps("F54?", ["F54"], rows)
    assert "conflicting_counts" not in evidence_gaps("F54 và F86?", ["F54", "F86"], rows)
    assert evidence_gaps("F54?", ["F54"], rows[1:]) == ["review_only"]
    assert evidence_gaps("F54?", ["F54"], []) == ["no_sources"]


def test_prompt_checks_after_cut_preserve_source_and_query(monkeypatch):
    q = "Cổng CN3 của F86 cấp nguồn thế nào?"
    state = _state(q, _analysis(_sub_query(q, "guide.installation", ["F86"])))
    row = _match(1)
    row.content = "abcdefghij CN3 power supply"
    repo = Repository({("technical_docs", ("installation",), ("F86",)): [row]})
    asyncio.run(ExecutionStage(retriever=_retriever(repo)).execute(state))
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", True)
    limited = AnswerComposer(None, source_char_limit=10).build_messages(state)[-1]["content"]
    assert "missing_code" in limited and "missing_term" in limited and "abcdefghij" in limited
    full = AnswerComposer(None).build_messages(state)[-1]["content"]
    assert "evidence_gaps" not in full and "S1" in full and row.content in full
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", False)
    assert "evidence_gaps" not in AnswerComposer(None, source_char_limit=10).build_messages(state)[-1]["content"]
