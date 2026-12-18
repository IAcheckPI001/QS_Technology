"""Khóa ổn định chỉ mở rộng các mẫu được kiểm soát, không phụ thuộc điểm vector."""
import pytest

from app.modules.chatbot.analysis.analyzer import build_analysis
from app.modules.chatbot.retrieval.review_lookup import (
    attribute_conflict, candidate_keys, can_match_near, lookup_hash, scoped_lookup,
)
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import ConversationMessage
from app.util.knowledge_key import knowledge_key
from tests.chatbot.agent_fakes import sub_query
from tests.chatbot.test_axis_lookup import make_state


def analyzed(origin, query, model="F86", attr="max_axis"):
    state = make_state(origin, ChannelType.CRM)
    sq = sub_query(query, "lookup.product_info", [model])
    sq["spec_attributes"] = [attr]
    state.analysis = build_analysis([sq])
    return state


@pytest.mark.parametrize("model", ["F54", "F86", "F10T"])
@pytest.mark.parametrize("phrase", [
    "{} có bao nhiêu trục?", "{} có mấy trục ạ?", "{} hỗ trợ mấy trục?", "{} có bao nhiêu trục ạ?",
    "Model {} điều khiển được mấy trục?", "Bộ điều khiển {} có mấy trục?", "{} mấy trục?",
    "{} điều khiển được bao nhiêu trục?", "Số trục của {} là bao nhiêu?", "Số trục tối đa của {} là bao nhiêu.",
])
def test_legacy_keys(model, phrase):
    first = f"{model} có mấy trục?"
    query = phrase.format(model)
    state = analyzed(query, query, model)
    assert not attribute_conflict(state)
    scope = ("product_catalog", [model], False)
    digest = scoped_lookup(lookup_hash(state), *scope)
    old = knowledge_key(first, *scope)
    assert old in candidate_keys(query, *scope, digest)
    assert digest == scoped_lookup(lookup_hash(analyzed(first, first, model)), *scope)
    assert candidate_keys(query, *scope, None) == [knowledge_key(query, *scope)]
    for other in [("technical_docs", [model], False), ("product_catalog", [model], True),
                  ("product_catalog", ["F86", "F54"], False)]:
        assert old not in candidate_keys(query, *other, digest)
        assert digest != scoped_lookup(lookup_hash(state), *other)


@pytest.mark.parametrize("model", ["F54", "F86", "F10T"])
@pytest.mark.parametrize("suffix", [
    "chính", "PLC", "nội suy", "khi dùng EtherCAT", "không dùng PLC", "chạy đồng thời",
    "ảo", "trong năm 2025", "trên kênh 2", "với driver 24 V",
])
def test_lossy_rewrite_is_not_reviewable(model, suffix):
    plain = f"{model} có mấy trục?"
    original = f"{model} có mấy trục {suffix}?"
    assert attribute_conflict(analyzed(original, plain, model))
    assert attribute_conflict(analyzed(plain, original, model))
    assert not can_match_near(original, plain, strict=True)
    assert not can_match_near(plain, original, strict=True)


def test_unrelated_direction_never_matches_even_if_vectors_identical():
    for a, b in [("F86 có mấy trục?", "F86 có mấy trục chính?"),
                 ("F86 có ngõ ra nào?", "F86 có ngõ vào nào?"),
                 ("F86 PLC", "F86 encoder")]:
        assert can_match_near(a, b, strict=False)
        assert not can_match_near(a, b, strict=True)


def test_repeat_same_scope_only():
    origin = "F86 hỗ trợ bao nhiêu trục chính?"
    first = analyzed(origin, origin, attr="spindle")
    second = analyzed(origin, "Số trục chính của F86?", attr="spindle")
    assert lookup_hash(first) and lookup_hash(second) == lookup_hash(first)
    assert lookup_hash(first) != lookup_hash(analyzed(origin, origin))
    second.context.conversation.history = [ConversationMessage(role="user", content="F54?", message_id="p")]
    assert lookup_hash(first) != lookup_hash(second)
    second.analysis.resumed = True
    assert lookup_hash(second) is None
    assert attribute_conflict(analyzed(origin, "F86 có mấy trục?", attr="spindle"))


def test_mixed_history_does_not_expand_legacy_keys():
    query = "F86 có mấy trục?"
    state = analyzed(query, query)
    first = lookup_hash(state)
    state.context.conversation.state.last_models = ["F54"]
    assert first and lookup_hash(state) != first


def test_comparison_feedback_uses_unique_key_and_never_nearest(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock
    from app.core.config import settings
    from app.modules.learning_ai.review.feedback import FeedbackService, ReviewError

    for flag in ("retrieval_comparison_focus_enabled", "crm_review_comparison_exact_enabled",
                 "crm_review_semantic_key_enabled", "crm_review_evidence_lab"):
        monkeypatch.setattr(settings, flag, True)
    reviews = AsyncMock()
    service = FeedbackService(reviews, None, None, None)
    scope = dict(question="So sánh F86 với F54", domain="product_catalog", models=["F54", "F86"], internal=False)
    old = knowledge_key("So sánh bộ điều khiển F54 và F86", "product_catalog", scope["models"], False)
    reviews.matching_keys.return_value = [old]
    reviews.current.return_value = {"knowledge_key": old}
    assert asyncio.run(service._target("lab", "new", scope))[0] == old
    assert old in reviews.matching_keys.await_args.kwargs["keys"]
    reviews.matching_keys.return_value = [old, "second"]
    with pytest.raises(ReviewError, match="ambiguous_knowledge"):
        asyncio.run(service._target("lab", "new", scope))
    reviews.matching_keys.return_value = []
    reviews.current.return_value = None
    assert asyncio.run(service._target("lab", "new", scope, vector=[1])) == ("new", None, [1], False)
    reviews.nearest.assert_not_called()


def test_supplement_does_not_replace_original_sources():
    from app.modules.learning_ai.review.feedback import _review_sources, ReviewError

    scope = dict(linked_key="group", supplement_version=2, sources=[{"key": "display"}])
    current = dict(valid=True, version=2, sources=[{"key": "display"}, {"key": "general"}])
    assert _review_sources(scope, current, "group") == current["sources"]
    for patch in [dict(version=3), dict(valid=False), dict(sources=[{"key": "other"}])]:
        with pytest.raises(ReviewError, match="review_outdated"):
            _review_sources(scope, {**current, **patch}, "group")
    with pytest.raises(ReviewError, match="review_outdated"):
        _review_sources(scope, current, "different")
