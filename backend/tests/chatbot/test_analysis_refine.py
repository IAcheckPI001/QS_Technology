"""P1.4 chỉ được chọn rõ ràng trong lab qua prompt_version."""
import asyncio

import pytest

from app.modules.chatbot.analysis.refine import clearly_vietnamese, refine_technical_lookup
from app.modules.chatbot.extraction.registry import REGISTRY, extend_technical_coverage
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from tests.chatbot.agent_fakes import ScriptedToolProvider, analysis_output, sub_query
from tests.chatbot.test_axis_lookup import make_state


@pytest.mark.parametrize(("text", "detected"), [
    ("Con F86 bấm chạy nó cứ đứng im, đồng hồ vẫn đếm", True),
    ("Màn hình máy F54 có báo Alarm", True),
    ("F54", False), ("ok", False), ("Máy F10T", False), ("F86 servo alarm", False),
    ("¿Dónde está el parámetro del husillo?", False),
    ('What does "máy đang chạy" mean?', False),
    ("What does “máy đang chạy” mean?", False),
    ("Quelle est la vitesse de l'axe ?", False),
])
def test_language_requires_independent_signals(text, detected):
    assert clearly_vietnamese(text) == detected


@pytest.mark.parametrize(("query", "expected"), [
    ("F10T bù mòn dao theo X tính theo đường kính hay bán kính?", "guide.operation"),
    ("F10T đơn vị của tham số giới hạn mềm là gì?", "guide.configuration"),
    ("F10T có chức năng bù mòn dao không?", "lookup.product_info"),
    ("F10T có bao nhiêu trục?", "lookup.product_info"),
])
def test_parameter_lookup_does_not_drop_model_or_question(query, expected):
    raw = sub_query(query, "lookup.product_info", ["F10T"])
    result, = refine_technical_lookup(query, [raw])
    assert result["intent"] == expected
    assert result["product_models"] == ["F10T"]
    assert result["standalone_query"] == query
    assert raw["intent"] == "lookup.product_info"


@pytest.mark.parametrize("intent", ["handoff.human", "troubleshoot.error", "other.out_of_scope",
                                    "compare.product_models", "guide.installation"])
def test_no_override_other_routes_and_ambiguous_mentions(intent):
    q = "F10T tham số này tính theo đơn vị nào?"
    raw = sub_query(q, intent, ["F10T"])
    for items in [[raw], [raw, raw], [], [sub_query(q, "lookup.product_info", [])],
                  [sub_query(q, "lookup.product_info", ["F10T", "F54"])],
                  [sub_query(q, "lookup.product_info", ["F10T"], unresolved=["F99"])]]:
        assert refine_technical_lookup(q, items) == items


@pytest.mark.parametrize("version", [None, "v2", "v3"])
def test_opt_in_no_extra_model_call(version, monkeypatch):
    coverage = REGISTRY["coverage"]
    monkeypatch.setitem(coverage, "technical_docs", dict(coverage["technical_docs"]))
    extend_technical_coverage(["F10T"])
    question = "Máy F10T của mình bù mòn dao tính theo đơn vị nào?"
    state = make_state(question)
    raw = analysis_output(sub_query(question, "lookup.product_info", ["F10T"]))
    raw["language"] = "es"
    provider = ScriptedToolProvider(analysis_outputs=[raw])
    stage = AnalysisStage(provider, prompt_version=version)
    asyncio.run(stage.execute(state))
    assert len(provider.analysis_messages) == 1
    assert state.analysis.language == ("vi" if version == "v3" else "es")
    sq, = state.analysis.sub_queries
    assert sq.intent == ("guide.operation" if version == "v3" else "lookup.product_info")
    assert sq.retrieval_scope.targets[0].domain == ("technical_docs" if version == "v3" else "product_catalog")
