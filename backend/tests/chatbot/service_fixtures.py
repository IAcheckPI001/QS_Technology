"""Synthetic CRM turns with fake retrieval and explicit experimental flags."""
import asyncio

from app.core.config import settings
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import ConversationMessage
from app.modules.chatbot.stages.execution_stage import ExecutionStage
from tests.chatbot.test_answer_composer import _analysis, _sub_query
from tests.chatbot.test_axis_lookup import execute
from tests.chatbot.test_compact_analysis import pilot
from tests.chatbot.test_retrieval import FakeRepository, _match, _retriever


def widget(m, text):
    state = pilot(m, text)
    m.setattr(settings, "crm_dev_c2_tester", "")
    m.setattr(settings, "crm_review_enabled", True)
    return state


def previous(state, q="F86 dùng được RTCP không?", a="F86 hỗ trợ RTCP. [S1]"):
    conv = state.context.conversation
    conv.state.active_model = "F86"
    conv.state.last_models = ["F86"]
    for role, message in [("user", q), ("assistant", a)]:
        conv.history.append(ConversationMessage(role=role, message_id=str(len(conv.history)), content=message))


class Sources(FakeRepository):
    def __init__(self, hit):
        super().__init__(parents=[hit] if hit else [])
        self.hit = hit

    async def match(self, **kwargs):
        self.calls.append(kwargs)
        return [self.hit] if self.hit else []

    async def fetch_by_ids(self, ids, audiences=("public",), *, verified_tenant=None):
        return await super().fetch_by_ids(ids, audiences)


def evidence(m, question, content, verified=False):
    s = widget(m, question)
    previous(s)
    m.setattr(settings, "crm_lab_independent", True)
    assert execute(s, ChannelType.CRM)[0] == 0
    hit = _match(1, vector=1, fused=1).model_copy(update=dict(
        doc_id="test", content=content, section_title=question, section_path=[], assets=[],
        verified_key="test" if verified else None, verified_exact=verified,
        verified_question=question if verified else None, doc_version="1",
    )) if content else None
    repo = Sources(hit)
    asyncio.run(ExecutionStage(retriever=_retriever(repo)).execute(s))
    assert repo.calls and repo.calls[0]["verified_tenant"] == "qs_crm_dev"
    return s


def catalog(m, question):
    m.setattr(settings, "retrieval_catalog_listing_enabled", True)
    s = widget(m, question)
    s.analysis = _analysis(_sub_query(question, "lookup.product_catalog"))
    repo = Sources(_match(1, vector=1, fused=1).model_copy(update={
        "content": "Danh mục bộ điều khiển CNC của QS.", "section_title": "Danh mục", "assets": []}))
    asyncio.run(ExecutionStage(retriever=_retriever(repo)).execute(s))
    return s
