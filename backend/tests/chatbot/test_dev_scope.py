from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.modules.chatbot.analysis.dev_profile import use_scope
from app.modules.chatbot.analysis.dev_followup import review_question, _recognize
from app.modules.chatbot.schemas.system import ConversationMessage
from app.modules.chatbot.stages.scope_answer import screen_tasks, task_input, render
from app.modules.learning_ai.review.feedback import _scope, ReviewError
from app.util.knowledge_key import knowledge_key
from tests.chatbot.test_compact_analysis import pilot
from tests.chatbot.test_standalone_lookup import lab  # noqa: F401


def test_independent_quotes_and_restrictions():
    _, refs = task_input([dict(query=q, sources=[dict(source_id=sid, content=q)])
                          for q, sid in [("Model A", "S1"), ("Model B", "S2")]])
    item = dict(source="S1", kind="direct", same_scope=True, complete=True,
                quote="Model A", restriction="", answer="A")
    assert render(screen_tasks(dict(T1=item, T2=item), refs)).startswith("1. A [S1]\n2. Chưa đủ")
    with pytest.raises(ValueError):
        screen_tasks(dict(T1=item), refs)
    for bad in [dict(kind="method"), dict(kind="ban", restriction="Model A"),
                dict(same_scope=False), dict(complete=False), dict(quote="invented"), dict(answer="A [S3]")]:
        assert screen_tasks(dict(T1={**item, **bad}, T2=item), refs)["T1"].text is None


def test_reopen_only_unchanged_scope(lab, monkeypatch):
    state = pilot(monkeypatch, "Còn F54?")
    monkeypatch.setattr(settings, "crm_dev_followup_enabled", True)
    question = "F54 có mấy trục?"
    state.analysis = _recognize(state, question)
    conv = state.context.conversation
    conv.history = [ConversationMessage(role="user", message_id="1", content="F86 có mấy trục?"),
                    ConversationMessage(role="assistant", message_id="2", content="F86 có 6 trục.")]
    conv.state.last_models = ["F86"]
    conv.state.active_model = "F86"
    assert review_question(state) == question
    state.input.message.text = "Còn F54 trục chính?"
    assert not review_question(state)
    key = knowledge_key(question, "product_catalog", ["F54"], False)
    chunk = dict(verified_key=key, doc_version="1", domain="product_catalog", score=1,
                 uses=[dict(prompt_chars=20)], section_title="Đã xác nhận · " + question)
    snap = dict(review_blocked=True, review_question=question, public_docs_only=True, product_models=["F54"],
                chunks=[chunk], retrieval_tasks=[{}], retrieval_status="ok")
    turn = SimpleNamespace(status="completed", model="test", query_origin="Còn F54?", answer="4",
                           origin="live", channel="crm", retrieval_snapshot=snap)
    assert _scope(turn)[1]["confirmed_version"] == 1
    for patch in [dict(score=0.9), dict(verified_key="different"), dict(section_title="wrong")]:
        snap["chunks"] = [{**chunk, **patch}]
        with pytest.raises(ReviewError):
            _scope(turn)


def test_widget_scope_tester(lab, monkeypatch):
    state = pilot(monkeypatch, "F54 có bao nhiêu trục?")
    monkeypatch.setattr(settings, "crm_dev_scope_enabled", True)
    monkeypatch.setattr(settings, "crm_dev_scope_tester", "workspace-dev-staff")
    assert not use_scope(state)
    state.principal.acting_user_id = "workspace-dev-staff"
    assert use_scope(state)
    state.request_context.verified_tenant = None
    assert not use_scope(state)
