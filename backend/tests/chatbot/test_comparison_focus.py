"""D-014 vẫn giữ hạn mức theo model. Bản duyệt chỉ theo nhóm chính xác."""
import asyncio

import pytest

from app.core.config import settings
from app.modules.chatbot.retrieval import Retriever, RetrieverConfig
from app.modules.chatbot.retrieval.comparison import comparison_focus, exact_comparison, prioritize
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from app.modules.chatbot.tools.product_docs import build_output, product_docs_guide
from tests.chatbot.test_retrieval import (
    FakeEmbedder, FakeRepository, _analysis, _match, _request, _state, _sub_query,
)


def request(query, origin=None):
    req = _request("product_catalog", (), ("F54", "F86"), "comparison")
    req.queries[0].query = query
    req.comparison_origin = origin or query
    return req


@pytest.mark.parametrize("text, mode", [
    ("So sánh F54 với F86", "overview"),
    ("Khác biệt giữa F54 và F86 là gì?", "overview"),
    ("Tư vấn lựa chọn giữa F54 và F86", "overview"),
    ("Lựa chọn giữa F54 và F86 cho máy có 2 đầu", "original"),
    ("Tôi đang phân vân giữa F54 và F86, nên chọn loại nào?", "overview"),
    ("F54 với F86 về tuổi thọ dao", "focused"),
    ("So sánh F54 và F86 về DWO và RTCP", "focused"),
    ("So sánh F54 và F86 khi nhiệt độ 70 độ", "original"),
    ("So sánh F54 và F86 về tùy chọn ZXY3", "original"),
])
def test_scope(text, mode):
    assert comparison_focus(request(text)).mode == mode


def test_rewrite_cannot_drop_the_feature_or_change_a_condition():
    query = "So sánh F54 và F86"
    req = request(query, query + " về RTCP")
    assert comparison_focus(req).mode == "focused"
    assert not exact_comparison(req)
    assert not exact_comparison(request(query, query + " khi cắt nhôm"))
    assert not exact_comparison(request(query, "So sánh F54 với F10T"))
    assert not exact_comparison(request("So sánh hai model trên"))
    assert not exact_comparison(request("F54 và F86 với USB", "F54 và F86 và USB"))
    assert exact_comparison(request(query, "So sánh F54 với F86"))
    req.comparison_origin = query
    req.spec_attributes = ["custom"]
    assert comparison_focus(req).mode == "original"
    req.spec_attributes = []
    req.domain = "technical_docs"
    assert comparison_focus(req).mode == "original"
    assert not exact_comparison(req)


def doc(i, text):
    return _match(i).model_copy(update={"content": text})


def test_axis_does_not_mean_plc_or_multi_axis():
    docs = [doc(1, "Max. PLC Axis control: 8"), doc(2, "Multi axis control mode"),
            doc(3, "Axis control: 6 axis")]
    scope = comparison_focus(request("So sánh số trục của F54 và F86"))
    assert [m.id for m in prioritize(docs, scope)] == [3, 1, 2]


@pytest.mark.parametrize("enabled, suffix, expected", [
    (False, "", ["1", "3"]),
    (True, "", ["2", "4"]),
    (True, " về RTCP", ["1", "3"]),
    (True, " về chức năng chưa xác định", ["1", "3"]),
])
def test_focus_does_not_reserve_general_slots(monkeypatch, enabled, suffix, expected):
    monkeypatch.setattr(settings, "retrieval_comparison_focus_enabled", enabled)
    repo = FakeRepository({
        ("product_catalog", (), (code,)): [doc(i, "RTCP"), doc(i + 1, "Monitor size, Dimension, Axis control")]
        for i, code in [(1, "F54"), (3, "F86")]
    })
    emb = FakeEmbedder()
    retriever = Retriever(emb, repo, RetrieverConfig(compare_per_model=1, compare_shared=0))
    result = asyncio.run(retriever.search([request("So sánh F54 với F86" + suffix)]))
    assert [hit.chunk_id for hit in result.hits] == expected
    assert len(repo.calls) == 2 and len(emb.calls) == 1
    assert all("verified_tenant" not in call for call in repo.calls)


class ScopedRepository(FakeRepository):
    async def fetch_by_ids(self, ids, audiences, *, verified_tenant=None):
        if -1 in ids:
            assert verified_tenant == "lab"
        return await super().fetch_by_ids(ids, audiences)


@pytest.mark.parametrize("enabled, changed, revoked", [
    (True, False, False), (False, False, False), (True, True, False), (True, False, True)
])
def test_exact_group_review_and_tool_contract(monkeypatch, enabled, changed, revoked):
    monkeypatch.setattr(settings, "retrieval_comparison_focus_enabled", True)
    monkeypatch.setattr(settings, "crm_review_semantic_key_enabled", True)
    monkeypatch.setattr(settings, "crm_review_comparison_exact_enabled", enabled)
    q = "So sánh F54 và F86 về RTCP"
    state = _state(q + (" trong chế độ X" if changed else ""),
                   _analysis(_sub_query(q, "compare.product_models", ("F54", "F86"), ("rtcp",))))
    state.request_context = state.request_context.model_copy(update={"verified_tenant": "lab"})
    exact = doc(1, "RTCP là tùy chọn của F86").model_copy(update={
        "id": -1, "verified_key": "group", "verified_question": q, "verified_exact": True,
    })
    repo = ScopedRepository({
        ("product_catalog", (), ("F54",)): [exact] if enabled and not changed else [doc(2, "F54")],
        ("product_catalog", (), ("F86",)): [doc(3, "F86")],
    }, revoked=[-1] if revoked else [])
    asyncio.run(ExecutionStage(retriever=Retriever(FakeEmbedder(), repo)).execute(state))
    first, second = repo.calls
    assert "verified_tenant" not in second
    if enabled and not changed:
        assert first["comparison_models"] == ["F54", "F86"]
        assert first["review_question"] == q
        groups = build_output(state).sources
        assert [s.content for g in groups for s in g.sources] == ([] if revoked else [exact.content])
    else:
        assert "verified_tenant" not in first


def test_guide_is_opt_in(monkeypatch):
    monkeypatch.setattr(settings, "retrieval_comparison_focus_enabled", False)
    assert "Mở đầu bằng số trục" in product_docs_guide()
    monkeypatch.setattr(settings, "retrieval_comparison_focus_enabled", True)
    assert "chỉ đối chiếu đúng yêu cầu" in product_docs_guide()
    assert "Axis control" in product_docs_guide()
    assert "Mở đầu bằng số trục" not in product_docs_guide()


@pytest.fixture
def review_lab(monkeypatch):
    for flag in ("retrieval_comparison_focus_enabled", "crm_review_comparison_exact_enabled",
                 "crm_review_semantic_key_enabled", "crm_review_evidence_lab"):
        monkeypatch.setattr(settings, flag, True)


def test_review_aliases_are_symmetric_and_opt_in(review_lab, monkeypatch):
    from app.modules.chatbot.retrieval.review_lookup import candidate_keys
    from app.util.knowledge_key import knowledge_key

    original = "So sánh bộ điều khiển F86 và F54"
    other = "Đối chiếu hai model F54 với F86 giúp mình?"
    args = ("product_catalog", ["F54", "F86"], False)
    assert exact_comparison(request(original, other))
    keys = candidate_keys(other, *args, None)
    assert knowledge_key(original, *args) in keys
    assert knowledge_key(other, *args) in keys
    assert keys == candidate_keys(original, *args, None)
    assert len(keys) <= 72
    assert "chưa xác nhận được kết hợp" in product_docs_guide()
    monkeypatch.setattr(settings, "crm_review_evidence_lab", False)
    assert not exact_comparison(request(original, other))
    assert candidate_keys(other, *args, None) == [knowledge_key(other, *args)]
    assert "chưa xác nhận được kết hợp" not in product_docs_guide()


@pytest.mark.parametrize("other,same", [
    ("F86 và F54 có gì khác nhau về RTCP?", True),
    ("So sánh sự khác nhau về RTCP giữa F86 và F54", True),
    ("So sánh F54 với F86", False),
    ("So sánh F54 với F86 về TWP", False),
    ("So sánh F54 với F86 về RTCP nếu dùng EtherCAT", False),
    ("So sánh F54 với F86 về RTCP và ATC", False),
    ("So sánh F54 với F10T về RTCP", False),
    ("So sánh F54 với F86 không có RTCP", False),
])
def test_review_alias_scope(review_lab, other, same):
    from app.modules.chatbot.retrieval.review_lookup import review_scope_changed

    q = "So sánh F54 và F86 về RTCP"
    assert exact_comparison(request(q, other)) is same
    assert review_scope_changed(other, q, "product_catalog", ["F54", "F86"]) is not same
