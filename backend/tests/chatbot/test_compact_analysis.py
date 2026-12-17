"""P1.5 preserves the typed plan and isolates the compact provider contract."""
import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from app.modules.chatbot.analysis.analyzer import AnalysisError, QueryAnalyzer
from app.core.config import settings
from app.modules.chatbot.analysis.dev_profile import use_c2
from app.modules.chatbot.analysis.prompt import compact
from app.modules.chatbot.extraction.schema_builder import build_output_schema
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from evals.analysis_profiles import hybrid_arm, profile_for_turn, single_answer
from tests.chatbot.test_standalone_lookup import crm, lab  # noqa: F401
from app.modules.chatbot.schemas.system import ConversationMessage
from tests.chatbot.agent_fakes import analysis_output, sub_query
from tests.chatbot.test_axis_lookup import make_state


def result(q):
    original = sub_query(q, "guide.operation", ["F86"])
    return analysis_output({key: original[name] for key, name in compact._FIELDS.items()})


def test_compact_is_lossless_for_nonempty_fields():
    raw = sub_query("Chọn bộ", "lookup.product_catalog", ["F86"], unresolved=["F20"],
                    ci=["ethercat"], excluded=["pulse_train"], match="any", unmapped=["6 trục"])
    raw["spec_attributes"] = ["max_axis"]
    raw["history_conflict"] = True
    encoded = {k: raw[v] for k, v in compact._FIELDS.items()}
    assert compact.expand(analysis_output(encoded), "") == analysis_output(raw)
    old = build_output_schema()["properties"]["sub_queries"]["items"]
    new = compact.compact_schema()["properties"]["sub_queries"]["items"]
    assert set(new["required"]) == set(compact._FIELDS)
    assert all(new["properties"][key] == old["properties"][name] for key, name in compact._FIELDS.items())
    assert old["additionalProperties"] is new["additionalProperties"] is False


@pytest.mark.parametrize("ctx", ["<history>abc</history>", "<state>x</state>", "<pending>F54</pending>", "<query>x</query>"])
def test_copy_not_permitted_outside_one_query(ctx):
    with pytest.raises(ValueError, match="invalid_copy_scope"):
        compact.expand(result("="), ctx + "<query>F86</query>")


def pilot(monkeypatch, q):
    state = crm(q)
    state.principal = state.principal.model_copy(update={
        "subject_id": "qs_crm_widget", "tenant_id": "qs_crm_dev",
        "authn_method": "service_key", "acting_user_id": "tester",
    })
    state.request_context.verified_tenant = "qs_crm_dev"
    monkeypatch.setattr(settings, "crm_review_conditions_enabled", True)
    monkeypatch.setattr(settings, "retrieval_evidence_enabled", True)
    monkeypatch.setattr(settings, "crm_dev_c2_tester", "tester")
    return state


def test_c2_is_for_the_dev_pipeline_tester_only(lab, monkeypatch):
    state = pilot(monkeypatch, "F86 báo lỗi khi chạy chương trình.")
    assert use_c2(state)
    for obj, name, value in [
        (state.principal, "acting_user_id", "another"),
        (state.principal, "tenant_id", "other"),
        (state.request_context, "widget_agent", True),
        (state.request_context, "verified_tenant", None),
        (settings, "crm_review_conditions_enabled", False),
        (settings, "crm_dev_c2_tester", ""),
    ]:
        with monkeypatch.context() as m:
            m.setattr(obj, name, value)
            assert not use_c2(state)


@pytest.mark.parametrize("invalid", [True, False])
def test_dev_compact_falls_back_only_on_invalid_structure(lab, monkeypatch, invalid):
    q = "F86 báo lỗi khi chạy chương trình."
    state = pilot(monkeypatch, q)
    provider = AsyncMock()
    provider.chat_complete_json.side_effect = [
        {"sub_queries": [{}]} if invalid else result("="),
        analysis_output(sub_query(q, "guide.operation", ["F86"])),
    ]
    asyncio.run(AnalysisStage(provider).execute(state))
    calls = provider.chat_complete_json.await_args_list
    assert len(calls) == 1 + invalid
    assert calls[0].kwargs["response_format"]["json_schema"]["schema"] == compact.compact_schema()
    assert state.analysis.sub_queries[0].standalone_query == q


@pytest.mark.parametrize("case", ["language", "multi", "pending", "missing"])
def test_unsafe_copy_rejected(case):
    data = result("=")
    if case == "language":
        data["language"] = "en"
    elif case == "multi":
        data["sub_queries"] *= 2
    elif case == "pending":
        data["pending_answer"] = "F54"
    else:
        del data["sub_queries"][0]["q"]
    with pytest.raises(ValueError):
        compact.expand(data, "<query>F86</query>")


def test_query_marker_never_appears_in_plan():
    provider = AsyncMock()
    provider.chat_complete_json.return_value = json.dumps(result("="))
    stage = AnalysisStage(provider, prompt_version="v4_compact")
    q = "F86 muốn chép ngược từ bộ nhớ ra USB, không chạy thì làm thế nào?"
    state = make_state(q)
    asyncio.run(stage.execute(state))
    sub, = state.analysis.sub_queries
    assert sub.standalone_query == q and sub.entities.product_models == ["F86"]
    kwargs = provider.chat_complete_json.await_args.kwargs
    assert kwargs["response_format"]["json_schema"]["schema"] == compact.compact_schema()
    assert "Chép từ máy ra USB" in kwargs["messages"][0]["content"]


def test_error_and_dynamic_context_isolation():
    provider = AsyncMock()
    provider.chat_complete_json.return_value = result("=")
    analyzer = QueryAnalyzer(provider, prompt_version="v4_compact")
    hist = "<history>trước</history><query>F54</query>"
    with pytest.raises(AnalysisError) as exc:
        asyncio.run(analyzer.analyze_raw(hist))
    assert exc.value.code == "analysis_invalid_output"
    first, _ = analyzer.request_parts(hist)
    second, _ = analyzer.request_parts("<query>USB</query>")
    assert "Sau khi hỏi F86" in first and "Sau khi hỏi F86" not in second
    assert "<examples_by_context>" not in first + second
    for v in (None, "v2", "v3", "v4", "v4_examples"):
        a = QueryAnalyzer(None, prompt_version=v)
        assert a.request_parts(hist)[1] == build_output_schema()


def test_profiles_only_vary_effort_for_followups():
    assert profile_for_turn("D", has_context=True) == profile_for_turn("M", has_context=True)
    assert profile_for_turn("D", has_context=False) == profile_for_turn("B3", has_context=False)
    with pytest.raises(KeyError):
        profile_for_turn("missing", has_context=True)


def test_hybrid_uses_only_pre_analysis_inputs(lab):
    state = crm("F86 báo lỗi khi chạy chương trình.")
    assert hybrid_arm(state) == "B3"
    state.context.conversation.history.append(ConversationMessage(role="user", message_id="prev", content="F54"))
    assert hybrid_arm(state) == "A"
    assert hybrid_arm(crm("F86 cho mở tệp từ thẻ nhớ không?")) == "A"
    assert hybrid_arm(crm("So sánh F54 và F86")) == "A"
    assert hybrid_arm(crm("Bộ này dùng cho máy tiện?")) == "A"
    assert hybrid_arm(make_state("F86 báo lỗi khi chạy chương trình.")) == "A"


@pytest.mark.parametrize("mode", ["full", "overview", "general"])
def test_short_answer_preserves_source_and_skips_unsupported_modes(mode):
    task = {"kind": "retrieve", "status": "completed", "queries": ["F86"]}
    group = {"query": "F86", "answer_mode": mode, "sources": [{"source_id": "S1", "verified": True}]}

    def build(tasks):
        return [{"role": "system", "content": "original"},
                {"role": "user", "content": f"<task_results>{json.dumps(tasks)}</task_results>"
                                            f"<sources>{json.dumps([group])}</sources>"}]

    messages = build([task])
    result = single_answer(messages)
    assert result[1:] == messages[1:]
    assert messages[0]["content"] == "original"
    assert (result[0] != messages[0]) == (mode == "full")
    for special in (build([task, task]), build([dict(task, status="failed")]), build([])):
        assert single_answer(special) == special
    messages[1]["content"] += "<clarification>{}</clarification>"
    assert single_answer(messages) == messages
