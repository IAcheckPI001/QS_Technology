"""Phản hồi cho một lượt đã ghi xong (D-020). Không giữ khóa DB khi chờ privacy hay embedding, không lấy lease phiên.

Nhân viên Xác nhận hoặc Sửa thì xuất bản trực tiếp, trừ khi đụng câu do chuyên gia duyệt, mâu thuẫn với bản
đã duyệt, có nhiều câu gần nghĩa hoặc thua ghi đồng thời: khi đó vào hàng chờ chuyên gia kèm lý do. Hỏi luôn
vào hàng chờ chuyên gia.
"""
import asyncio
import logging
from typing import Literal
from uuid import UUID

from app.core.config import settings
from app.db.models.support_chat import SupportChatHistory
from app.modules.chatbot.repositories.chat_session_repository import ChatSessionRepository
from app.modules.chatbot.repositories.history_repository import HistoryRepository
from app.modules.chatbot.retrieval import review_paraphrase
from app.modules.chatbot.retrieval.comparison import comparison_aliases_enabled, comparison_context_enabled
from app.modules.chatbot.retrieval.review_lookup import (
    review_scope_changed, candidate_keys, matches_review, scoped_lookup,
)
from app.modules.chatbot.retrieval.retriever import QueryEmbedder
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.security.principal import PrincipalContext
from app.modules.chatbot.schemas.system.security import SecurityAction
from app.modules.chatbot.services.crm_widget import CALLBACK_INTEGRATION, CRM_DEV_TENANT, REVIEWER_ID, WIDGET_INTEGRATION
from app.modules.chatbot.services.session_access import session_accessible
from app.modules.chatbot.services.turn_sources import summarize_turn
from app.modules.chatbot.sources import without_source_ids
from app.modules.chatbot.stages.security import SecurityStage
from app.util.embeddings import validate_vectors
from app.util.knowledge_key import knowledge_key

from ..repositories.reviews import ReviewRepository
from ..repositories.drafts import DraftRepository
from ..ingestion.source_document import build_source_document
from ..privacy.pipeline import PrivacyPipeline
from ..privacy.schemas import PrivacyCheckUnavailable
from ..privacy.pii_patterns import find_regex_spans
from ..schemas.feedback import (
    DecisionFields, Feedback, PendingReview, ReviewAccess, ReviewDecision, ReviewLookup, ReviewResult,
    ReviewUpdate, WidgetDecision,
)
from .compare import compare_answers

logger = logging.getLogger(__name__)

# verified_answers.embedding là vector(1536).
VECTOR_DIMENSIONS = 1536
Outcome = Literal["publish", "keep", "expert"]


class ReviewError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code
        super().__init__(code)


def _result(row, turn, payload: Feedback | None = None) -> ReviewResult:
    if payload and (row is None or (row["action"], row["proposed"]) != (payload.action, payload.proposed)):
        raise ReviewError(409, "feedback_already_submitted")
    answer = None
    if row["status"] == "published":
        answer = row["correction"] or row["proposed"] or turn.answer
    return ReviewResult(history_id=row["history_id"], status=row["status"], answer=answer,
                        version=row["published_version"],
                        reason=row["review_reason"] if row["status"] in ("pending", "conflict") else None)


def _relaxed() -> bool:
    return settings.crm_review_draft_relaxed


_FAILED_RETRIEVAL = frozenset({"error", "partial_error", "incomplete"})


def _review_sources(scope, current, key):
    if "supplement_version" in scope:
        if (not current or key != scope["linked_key"] or current["version"] != scope["supplement_version"]
                or not current["valid"] or any(ref not in current["sources"] for ref in scope["sources"])):
            raise ReviewError(409, "review_outdated")
        return current["sources"]
    return scope["sources"] or (current["sources"] if current else [])


def _scope(turn):
    snapshot = turn.retrieval_snapshot or {}
    # Chỉ dùng nguồn đã có mặt sau khi cắt theo ngân sách.
    chunks = [c for c in snapshot.get("chunks", []) if any(
        u.get("prompt_chars") for u in c.get("uses", []))]
    domains = {c["domain"] for c in chunks if c.get("domain")}
    reopened = snapshot.get("review_question") if settings.crm_dev_followup_enabled else None
    question = (reopened or turn.normalized_query or turn.query_origin).strip()
    if (turn.status != "completed" or turn.channel != "crm" or turn.origin != "live"
            or not turn.model or not turn.answer or not question
            or summarize_turn(snapshot).answer_source != "documents"
            # Tra cứu lỗi hoặc chưa xong: câu trả lời là thông báo của hệ thống, không phải tri thức.
            or snapshot.get("retrieval_status") in _FAILED_RETRIEVAL
            or len(domains) > 1 or "\n" in question or snapshot.get("choice")
            or (snapshot.get("review_blocked") and not reopened)):
        raise ReviewError(422, "turn_not_reviewable")
    # Nếu không có hit, bản bổ sung vẫn cần đúng domain chính mà retriever đã tra.
    domain = next(iter(domains), (snapshot.get("retrieval_domains") or ["technical_docs"])[0])
    models = sorted(set(snapshot.get("product_models", [])))
    internal = not snapshot.get("public_docs_only", False)
    refs = [{"doc_id": c["doc_id"], "key": c.get("chunk_key"),
             "version": c.get("doc_version"), "hash": c.get("content_hash")}
            for c in chunks if not c.get("verified_key")]
    links = {(c["verified_key"], int(c["doc_version"])) for c in chunks if c.get("verified_key")}
    if len(links) > 1:
        raise ReviewError(409, "ambiguous_knowledge")
    key = knowledge_key(question, domain, models, internal)
    # Chỉ gắn trực tiếp khi có đúng một nguồn đã duyệt, hoặc đúng câu hỏi đã chuẩn hoá.
    if links and not refs and not settings.crm_review_semantic_key_enabled:
        key = next(iter(links))[0]
    scope = dict(question=question, domain=domain, models=models, internal=internal, sources=refs)
    if reopened:
        if (not settings.crm_review_semantic_key_enabled or not snapshot.get("review_blocked")
                or internal or len(models) != 1 or len(chunks) != 1 or not links
                or snapshot.get("partial_no_hits") or snapshot.get("retrieval_status") != "ok"
                or len(snapshot.get("retrieval_tasks") or []) != 1 or chunks[0].get("score") != 1
                or chunks[0].get("section_title") != "Đã xác nhận · " + question
                or chunks[0].get("verified_key") != key):
            raise ReviewError(422, "turn_not_reviewable")
        scope.update(linked_key=key, confirmed_version=next(iter(links))[1])
        return key, scope
    if settings.crm_review_semantic_key_enabled:
        if (review_scope_changed(turn.query_origin, question, domain, models)
                or review_paraphrase.changed_scope(turn.query_origin, question, models)):
            raise ReviewError(422, "turn_not_reviewable")
        scope["lookup"] = scoped_lookup(snapshot.get("review_lookup"), domain, models, internal)
        if scope["lookup"] and review_paraphrase.allow_expansion(turn.query_origin, question, models):
            scope["expand"] = True
        if (scope["lookup"] and settings.crm_review_io_alias_enabled and domain == "technical_docs"
                and snapshot.get("review_io_alias")):
            scope["io_alias"] = scoped_lookup(snapshot["review_io_alias"], domain, models, internal)
        if (links and refs and comparison_context_enabled()
                and domain == "product_catalog" and len(models) == 2):
            # Dòng bổ sung chỉ trích một phần bộ nguồn cũ. Giữ đầy đủ căn cứ khi duyệt lại.
            scope["linked_key"], scope["supplement_version"] = next(iter(links))
        if links and not refs:
            scope["linked_key"] = next(iter(links))[0]
    return key, scope


def decide_route(action: str, answer: str, current, *, ambiguous: bool = False) -> tuple[Outcome, str | None]:
    """Bảng quyết định D-020 cho thao tác của nhân viên. `current` là bản đã duyệt cùng ý, nếu có."""
    if action == "ask":
        return "expert", None
    if ambiguous:
        return "expert", "ambiguous"
    if current is None:
        return "publish", None
    comparison = compare_answers(current["answer"], answer)
    if current["valid"]:
        # Xác nhận một bản AI diễn đạt lại không phải đính chính: giữ phiên bản.
        if comparison == "same" or (action == "confirm" and comparison == "supplement"):
            return "keep", None
        if current["approved_by"] == "expert":
            return "expert", "expert_owned"
        if comparison == "contradiction":
            return "expert", "contradiction"
        return "publish", None
    # Nguồn của bản đã duyệt đổi hoặc bị rút: nhân viên làm mới được bản của nhân viên.
    if current["approved_by"] == "expert":
        return "expert", "source_changed"
    return "publish", None


def _unsafe(answer: str) -> bool:
    return not answer or bool(find_regex_spans(answer)) or SecurityStage().inspect(answer).action == SecurityAction.BLOCK


def _keep_expert_draft(draft, current, answer):
    # Giữ quyền duyệt của chuyên gia. Duyệt lần đầu trên bản nhân viên vẫn nâng quyền.
    return bool(draft and current and current["approved_by"] == "expert"
                and compare_answers(current["answer"], answer) == "same")


class FeedbackService:
    def __init__(self, reviews: ReviewRepository, history: HistoryRepository, sessions: ChatSessionRepository,
                 privacy: PrivacyPipeline | None, embedder: QueryEmbedder | None = None):
        self.reviews = reviews
        self.history = history
        self.sessions = sessions
        self.privacy = privacy
        self.embedder = embedder

    @staticmethod
    def access(principal: PrincipalContext) -> ReviewAccess:
        if (principal.authn_method != "service_key" or principal.subject_id != WIDGET_INTEGRATION
                or not principal.acting_user_id):
            raise ReviewError(403, "integration_forbidden")
        experts = settings.crm_review_experts.get(principal.tenant_id, ())
        drafts = settings.crm_review_drafts_enabled
        if principal.tenant_id == CRM_DEV_TENANT or settings.crm_widget_user_id_only:
            drafts = drafts and settings.crm_widget_user_id_only and principal.tenant_id == CRM_DEV_TENANT
        return ReviewAccess(role="expert" if principal.acting_user_id in experts else "staff",
                            drafts=True if drafts else None)

    async def pending(self, principal: PrincipalContext) -> list[PendingReview]:
        if self.access(principal).role != "expert":
            raise ReviewError(403, "reviewer_forbidden")
        return [PendingReview.model_validate(row) for row in await self.reviews.pending(principal.tenant_id)]

    async def _check_privacy(self, session_id: UUID, texts: list[str]):
        if not self.privacy:
            raise ReviewError(503, "privacy_provider_not_configured")
        document = build_source_document(session_id, [
            SupportChatHistory(message_no=i, sender_role="staff", message_text=text)
            for i, text in enumerate(dict.fromkeys(texts), 1) if text
        ])
        # Không giữ transaction hoặc khóa DB trong khi đợi Ollama.
        await self.reviews.commit()
        try:
            result = await self.privacy.run(document)
        except PrivacyCheckUnavailable:
            raise ReviewError(503, "privacy_check_unavailable") from None
        if (result.pii_types_detected or result.flags_by_locator or result.unverified_findings
                or result.residual_redactions or result.document.units != document.units):
            raise ReviewError(422, "unsafe_knowledge")

    async def _embed(self, question: str) -> list[float]:
        # Không kiểm được câu gần nghĩa thì không xuất bản (fail-closed như privacy).
        if self.embedder is None or settings.embedding_dimensions != VECTOR_DIMENSIONS:
            raise ReviewError(503, "similarity_check_unavailable")
        await self.reviews.commit()
        try:
            vectors = await asyncio.wait_for(self.embedder.embed([question]), timeout=20)
            validate_vectors(vectors, 1, VECTOR_DIMENSIONS)
        except Exception as exc:
            logger.warning("review similarity check unavailable error=%s", type(exc).__name__)
            raise ReviewError(503, "similarity_check_unavailable") from None
        return vectors[0]

    async def _matching_key(self, tenant: str, scope: dict) -> str | None:
        keys = candidate_keys(scope["question"], scope["domain"], scope["models"],
                              scope["internal"], scope.get("lookup"))
        found = await self.reviews.matching_keys(
            tenant, domain=scope["domain"], models=scope["models"], internal=scope["internal"],
            keys=keys, lookups=[scope[k] for k in ("lookup", "io_alias") if scope.get(k)])
        if len(found) > 1:
            raise ReviewError(409, "ambiguous_knowledge")
        return found[0] if found else None

    async def _target(self, tenant: str, key: str, scope: dict, *, vector=None):
        """Bản đã duyệt cùng ý: trùng khóa, hoặc đúng một hàng gần nghĩa cùng điều kiện như lúc truy xuất."""
        strict = settings.crm_review_semantic_key_enabled
        if strict:
            key = await self._matching_key(tenant, scope) or key
        current = await self.reviews.current(tenant, key)
        if current is not None:
            return key, current, None, False
        if vector is None:
            vector = await self._embed(scope["question"])
        if (comparison_aliases_enabled() and scope["domain"] == "product_catalog"
                and len(scope["models"]) > 1):
            # Như khi đọc, không gắn bản sửa vào so sánh khác chỉ vì gần vector.
            return key, None, vector, False
        expand = bool(scope.get("expand") and review_paraphrase.enabled())
        minimum = review_paraphrase.CANDIDATE_FLOOR if expand else settings.crm_review_similarity
        near = [row for row in await self.reviews.nearest(
                    tenant=tenant, domain=scope["domain"], models=scope["models"], internal=scope["internal"],
                    embedding=vector, model=settings.embedding_model, minimum=minimum)
                if matches_review(scope["question"], row["question"], models=scope["models"],
                                  similarity=row["similarity"], expand=expand)]
        if len(near) == 1:
            return near[0]["knowledge_key"], near[0], vector, False
        return key, None, vector, len(near) > 1

    async def _check_session(self, principal: PrincipalContext, session_id: UUID):
        if principal.subject_id != WIDGET_INTEGRATION or not principal.acting_user_id:
            raise ReviewError(403, "integration_forbidden")
        session = await self.sessions.get_by_id(session_id)
        if session is None or not session_accessible(session, principal, ChannelType.CRM):
            raise ReviewError(404, "review_not_found")

    async def _owned_turn(self, principal: PrincipalContext, session_id: UUID, history_id: UUID):
        await self._check_session(principal, session_id)
        turn = await self.history.get_turn(session_id=session_id, history_id=history_id)
        if turn is None:
            raise ReviewError(404, "review_not_found")
        return turn

    async def updates(self, principal: PrincipalContext, lookup: ReviewLookup) -> list[ReviewUpdate]:
        await self._check_session(principal, lookup.session_id)
        drafts = self.access(principal).drafts
        rows = await self.reviews.updates(principal.tenant_id, lookup.session_id, lookup.history_ids,
                                          **({"drafts": True} if drafts else {}))
        updates = [ReviewUpdate.model_validate(row) for row in reversed(rows)]
        if drafts:
            for update in updates:
                if update.answer:
                    update.answer = without_source_ids(update.answer)
        return updates

    async def draft_sources(self, draft, key, current, scope, ambiguous):
        refs = _review_sources(scope, current, key)
        if "confirmed_version" in scope:
            if (not current or current["version"] != scope["confirmed_version"] or ambiguous
                    or current["question"] != scope["question"] or key != scope["linked_key"]):
                raise ReviewError(409, "review_outdated")
        elif _relaxed():
            # Bản duyệt hoặc nguồn đổi trong lúc soạn: đi tiếp trên bản mới nhất. Bảng quyết định D-020 và
            # điều kiện nguồn khi ghi (publish) vẫn chuyển chuyên gia khi cần.
            return refs
        if draft and (key != draft["knowledge_key"] or ambiguous != draft["ambiguous"]
                      or (current["version"] if current else 0) != draft["base_version"]):
            raise ReviewError(409, "review_outdated")
        if current and (not current["valid"] or current["domain"] != scope["domain"]
                        or list(current["product_models"]) != scope["models"]
                        or current["internal_only"] != scope["internal"]):
            raise ReviewError(409, "review_outdated")
        if not await self.reviews.sources_valid(refs, scope["internal"]):
            raise ReviewError(409, "review_outdated")
        return refs

    async def _consume(self, draft, key, current, scope, ambiguous=False):
        # Kiểm lại trong giao dịch ghi, kể cả khi nháp đã qua kiểm tra trước lúc soạn.
        await self.draft_sources(draft, key, current, scope, ambiguous)
        if not await DraftRepository(self.reviews.db).consume(draft):
            raise ReviewError(409, "review_outdated")

    async def submit(self, principal: PrincipalContext, payload: Feedback, *, draft=None) -> ReviewResult:
        access = self.access(principal)
        expert = access.role == "expert"
        if access.drafts and payload.action == "edit" and draft is None:
            raise ReviewError(409, "draft_required")
        if expert and payload.action != "edit":
            raise ReviewError(403, "reviewer_forbidden")
        turn = await self._owned_turn(principal, payload.session_id, payload.history_id)
        key, scope = _scope(turn)
        if "confirmed_version" in scope and not draft:
            raise ReviewError(422, "turn_not_reviewable")
        previous = await self.reviews.get(principal.tenant_id, turn.id)
        if previous:
            return _result(previous, turn, payload)
        texts = [turn.query_origin, scope["question"], turn.answer, payload.proposed or ""]
        if any(find_regex_spans(s) for s in texts):
            raise ReviewError(422, "unsafe_knowledge")
        answer = without_source_ids(payload.proposed or turn.answer)
        if payload.action != "ask" and _unsafe(answer):
            raise ReviewError(422, "unsafe_knowledge")
        if payload.proposed and SecurityStage().inspect(payload.proposed).action == SecurityAction.BLOCK:
            raise ReviewError(422, "unsafe_knowledge")
        await self._check_privacy(turn.session_id, texts)
        key, current, vector, ambiguous = await self._target(
            principal.tenant_id, key, scope, vector=draft["vector_json"] if draft else None)
        if scope.get("linked_key") and (not current or key != scope["linked_key"]) and not _relaxed():
            raise ReviewError(409, "review_outdated")
        await self._check_session(principal, turn.session_id)
        if draft:
            await self._consume(draft, key, current, scope, ambiguous)
        if expert:
            if ambiguous:
                raise ReviewError(409, "ambiguous_knowledge")
            # Chuyên gia sửa bản đã thấy. Không được ghi đè phiên bản thay đổi từ lúc chat.
            for chunk in [] if _relaxed() else (turn.retrieval_snapshot or {}).get("chunks", []):
                if (chunk.get("verified_key") == key and
                        (not current or int(chunk["doc_version"]) != current["version"])):
                    raise ReviewError(409, "review_outdated")
            unchanged = _keep_expert_draft(draft, current, answer)
            outcome, reason = ("keep" if unchanged else "publish"), None
        else:
            outcome, reason = decide_route(payload.action, answer, current, ambiguous=ambiguous)
        sources = _review_sources(scope, current, key)
        if outcome == "publish" and not await self.reviews.sources_valid(sources, scope["internal"]):
            if not expert:
                outcome, reason = "expert", "source_changed"
            elif not _relaxed():
                raise ReviewError(409, "review_outdated")
            # Chế độ nới, chuyên gia: không lỗi; ghi không đạt điều kiện nguồn nên phiếu thành `conflict`.
        row =await self.reviews.submit(tenant=principal.tenant_id, history_id=turn.id,
                                        sender=principal.acting_user_id, action=payload.action,
                                        proposed=payload.proposed, key=key,
                                        base=current["version"] if current else 0,
                                        route="expert" if outcome == "expert" else "direct", reason=reason)
        result = _result(row, turn, payload)
        # Chỉ lượt vừa chèn hàng (khóa FOR UPDATE) mới xuất bản; tab khác đọc lại kết quả.
        if row["status"] == "pending" and row["review_route"] == "direct":
            if outcome == "keep":
                row = await self.reviews.resolve(row, status="published", actor=principal.acting_user_id,
                                                 correction=None, version=current["version"])
            else:
                row = await self._publish(row, scope, current, answer, sources,
                                          approved_by="expert" if expert else "staff",
                                          actor=principal.acting_user_id, correction=None, embedding=vector)
                if expert and row["status"] != "published" and not _relaxed():
                    # Rollback cả ticket direct khi thua ghi đồng thời.
                    raise ReviewError(409, "review_outdated")
            result = _result(row, turn)
        await self.reviews.commit()
        return result

    async def decide(self, principal: PrincipalContext, history_id: UUID, payload: ReviewDecision) -> ReviewResult:
        if (principal.tenant_id in settings.crm_review_experts
                or principal.subject_id != CALLBACK_INTEGRATION or payload.reviewer_id != REVIEWER_ID):
            raise ReviewError(403, "reviewer_forbidden")
        return await self._decide(principal, history_id, payload, actor=REVIEWER_ID, widget=False)

    async def decide_widget(self, principal: PrincipalContext, history_id: UUID, payload: WidgetDecision,
                            *, draft=None) -> ReviewResult:
        access = self.access(principal)
        if access.role != "expert":
            raise ReviewError(403, "reviewer_forbidden")
        if access.drafts and payload.correction and draft is None:
            raise ReviewError(409, "draft_required")
        return await self._decide(principal, history_id, payload, actor=principal.acting_user_id,
                                  widget=True, draft=draft)

    async def _decide(self, principal: PrincipalContext, history_id: UUID, payload: DecisionFields,
                      *, actor: str, widget: bool, draft=None) -> ReviewResult:
        row = await self.reviews.get(principal.tenant_id, history_id)
        if row is None or row["review_route"] != "expert":
            raise ReviewError(404, "review_not_found")
        turn = await self.reviews.turn_for_review(principal.tenant_id, history_id)
        if row["status"] == "pending" and payload.correction:
            if _unsafe(without_source_ids(payload.correction)):
                raise ReviewError(422, "unsafe_knowledge")
            await self._check_privacy(turn.session_id, [payload.correction])
        if widget and _relaxed() and row["status"] == "pending" and not (turn.retrieval_snapshot or {}).get("review_question"):
            # Bản đã duyệt đổi từ lúc chuyên gia mở phiếu: quyết định trên bản mới nhất thay cho 409.
            latest = await self.reviews.current(row["tenant_id"], row["knowledge_key"])
            payload = payload.model_copy(update={"version": latest["version"] if latest else 0})
        vector = None
        if widget and row["status"] == "pending" and payload.decision == "approve" and payload.version == 0:
            # Xuất bản kèm vector để truy vấn gần nghĩa dùng được ngay, không đợi scheduler.
            _, scope = _scope(turn)
            vector = await self._embed(scope["question"])
        row = await self.reviews.get(principal.tenant_id, history_id, lock=True)
        if row["status"] == "pending" and widget:
            current = await self.reviews.current(row["tenant_id"], row["knowledge_key"])
            if payload.version != (current["version"] if current else 0):
                raise ReviewError(409, "review_outdated")
            if draft:
                await self._consume(draft, row["knowledge_key"], current, _scope(turn)[1])
            if row["base_version"] != payload.version:
                row = await self.reviews.escalate(row, reason="concurrent_update", base=payload.version)
        if row["status"] != "pending":
            if ((widget and (row["reviewer_id"] != actor or row["base_version"] != payload.version))
                    or (row["status"] == "rejected") != (payload.decision == "reject")
                    or row["correction"] != payload.correction):
                raise ReviewError(409, "review_already_resolved")
        elif payload.version != row["base_version"]:
            # Quyết định trên một tin cũ (vd. CRM gửi lại sau khi yêu cầu đã được gửi lần mới): không áp dụng.
            raise ReviewError(409, "review_outdated")
        elif payload.decision == "reject":
            row = await self.reviews.resolve(row, status="rejected", actor=actor, correction=None)
        else:
            answer = without_source_ids(payload.correction or row["proposed"] or turn.answer)
            if _unsafe(answer):
                raise ReviewError(422, "unsafe_knowledge")
            current = await self.reviews.current(row["tenant_id"], row["knowledge_key"])
            if (current["version"] if current else 0) != row["base_version"]:
                # Bản đã duyệt đổi kể từ khi gửi: gửi lại cho chuyên gia với bản hiện hành, không ghi đè.
                row = await self.reviews.escalate(row, reason="concurrent_update",
                                                  base=current["version"] if current else 0)
            else:
                _, scope = _scope(turn)
                sources = _review_sources(scope, current, row["knowledge_key"])
                if _keep_expert_draft(draft, current, answer):
                    row = await self.reviews.resolve(row, status="published", actor=actor,
                                                     correction=payload.correction, version=current["version"])
                else:
                    row = await self._publish(row, scope, current, answer, sources, approved_by="expert",
                                              actor=actor, correction=payload.correction, embedding=vector)
        await self.reviews.commit()
        return _result(row, turn)

    async def _publish(self, row, scope, current, answer, sources, *, approved_by, actor, correction,
                       embedding=None):
        if "confirmed_version" in scope:
            await self.draft_sources(None, row["knowledge_key"], current, scope, False)
        lookup = None
        if settings.crm_review_semantic_key_enabled:
            # Kiểm cả phiếu chờ có từ trước khi bật cờ, tránh duyệt vào sai thuộc tính.
            match = await self._matching_key(row["tenant_id"], scope)
            if (scope.get("linked_key") and (not current or row["knowledge_key"] != scope["linked_key"])
                    and not _relaxed()):
                raise ReviewError(409, "review_outdated")
            if match and match != row["knowledge_key"]:
                raise ReviewError(409, "ambiguous_knowledge")
            if current and not match:
                if (current["domain"] != scope["domain"] or list(current["product_models"]) != scope["models"]
                        or current["internal_only"] != scope["internal"]
                        or not matches_review(scope["question"], current["question"], models=scope["models"],
                                              similarity=None, expand=bool(scope.get("expand")))):
                    if _relaxed():
                        # Không ghi vào bản của câu khác: để chuyên gia chọn thay cho lỗi.
                        return await self.reviews.escalate(row, reason="ambiguous", base=current["version"])
                    raise ReviewError(409, "review_outdated")
            else:
                # Không biến một lần trùng vector thành khóa ổn định cho hai câu khác nhau.
                lookup = scope.get("lookup")
        # Gộp vào hàng đã có thì giữ phạm vi của hàng đó (khóa hoặc tìm gần đã bảo đảm cùng phạm vi).
        where = (dict(domain=current["domain"], models=list(current["product_models"]),
                      internal=current["internal_only"]) if current else
                 dict(domain=scope["domain"], models=scope["models"], internal=scope["internal"]))
        version = await self.reviews.publish(row, question=scope["question"], answer=answer, sources=sources,
                                             approved_by=approved_by, embedding=embedding,
                                             model=settings.embedding_model, **where)
        if version is not None:
            if lookup and not await self.reviews.bind_lookup(row["tenant_id"], lookup, row["knowledge_key"]):
                # Lỗi thoát khỏi transaction, rollback cả bản trả lời vừa ghi.
                raise ReviewError(409, "ambiguous_knowledge")
            return await self.reviews.resolve(row, status="published", actor=actor, correction=correction,
                                              version=version)
        if not await self.reviews.sources_valid(sources, where["internal"]):
            return await self.reviews.resolve(row, status="conflict", actor=actor, correction=correction,
                                              reason="source_changed")
        latest = await self.reviews.current(row["tenant_id"], row["knowledge_key"])
        return await self.reviews.escalate(row, reason="concurrent_update", base=latest["version"] if latest else 0)
