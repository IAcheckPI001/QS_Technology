"""Vòng góp ý chỉ tạo nháp. Hai đường ghi chính thức vẫn qua FeedbackService."""
from hashlib import sha256
import re
from uuid import UUID

from app.core.config import settings
from app.modules.chatbot.sources import without_source_ids

from ..repositories.drafts import DraftRepository
from ..schemas.drafts import Clarify, ComposeDraft, DraftAction, DraftCancelled, DraftContext, DraftPreview, DraftResult
from ..schemas.feedback import Feedback, WidgetDecision
from ..json_provider import JsonCompletionProvider
from .editor import check_revision, check_scope, compose, validate_facts
from .feedback import FeedbackService, ReviewError, _result, _scope, _unsafe


# Chế độ nới (CRM_REVIEW_DRAFT_RELAXED): bộ kiểm nội dung nháp chỉ cảnh báo, người duyệt quyết định.
_SOFT = {"draft_scope_changed": "scope_changed", "draft_unverified": "unverified"}


def _guard(warnings: list[str], check, *args, **kwargs):
    try:
        check(*args, **kwargs)
    except ReviewError as exc:
        if not settings.crm_review_draft_relaxed or exc.code not in _SOFT:
            raise
        if _SOFT[exc.code] not in warnings:
            warnings.append(_SOFT[exc.code])


# Chỉ chuẩn hóa nhãn thông số CNC nguyên dòng trong nguồn đã kiểm quyền.
_FEEDRATE = re.compile(
    r"^([ \t]*(?:[-*•][ \t]+)?feedrate[ \t]+override)[ \t]*:(?=[ \t]*[0-9]{1,3}"
    r"[ \t]*[-–][ \t]*[0-9]{1,3}[ \t]*%[ \t]*\r?$)", re.I | re.M)


def _technical_excerpt(text):
    return _FEEDRATE.sub(r"\1 =", text)


class DraftService:
    def __init__(self, feedback: FeedbackService, provider: JsonCompletionProvider):
        self.feedback = feedback
        self.reviews = feedback.reviews
        self.repo = DraftRepository(self.reviews.db)
        self.provider = provider

    async def _open(self, principal, payload):
        access = self.feedback.access(principal)
        if not access.drafts:
            raise ReviewError(404, "review_not_found")
        expert = access.role == "expert"
        if payload.queue_version is not None:
            if not expert:
                raise ReviewError(403, "reviewer_forbidden")
            ticket = await self.reviews.get(principal.tenant_id, payload.history_id)
            if not ticket or ticket["review_route"] != "expert":
                raise ReviewError(404, "review_not_found")
            turn = await self.reviews.turn_for_review(principal.tenant_id, payload.history_id)
        else:
            turn = await self.feedback._owned_turn(principal, payload.session_id, payload.history_id)
            ticket = await self.reviews.get(principal.tenant_id, payload.history_id)
        await self.repo.purge()
        return expert, turn, ticket

    async def _reference(self, principal, payload, draft_id, proof, expert):
        row = await self.repo.find(principal, payload, draft_id)
        if not row:
            raise ReviewError(409, "draft_expired")
        queue_moved = row["queued"] and row["base_version"] != payload.queue_version
        if (row["expert"] != expert or row["revision"] != proof.revision or row["digest"] != proof.digest
                or (queue_moved and not settings.crm_review_draft_relaxed)):
            raise ReviewError(409, "review_outdated")
        return row

    async def _context(self, principal, turn, ticket, expert, scope, key, version, previous):
        tenant = principal.tenant_id
        if version is not None:
            if ticket["status"] != "pending":
                raise ReviewError(409, "review_already_resolved")
            key = ticket["knowledge_key"]
            current = await self.reviews.current(tenant, key)
            vector, ambiguous = None, False
        else:
            if ticket:
                raise ReviewError(409, "feedback_already_submitted")
            key, current, vector, ambiguous = await self.feedback._target(
                tenant, key, scope, vector=previous["vector_json"] if previous else None)
            if ambiguous and expert:
                raise ReviewError(409, "ambiguous_knowledge")
        base = current["version"] if current else 0
        if not settings.crm_review_draft_relaxed and (
                (version is not None and base != version)
                or (scope.get("linked_key") and scope["linked_key"] != key)):
            raise ReviewError(409, "review_outdated")
        refs = await self.feedback.draft_sources(previous, key, current, scope, ambiguous)
        excerpts = await self.repo.excerpts(refs, scope["internal"])
        context = DraftContext(current_answer=current["answer"] if current else None, base_version=base)
        return context, key, vector, ambiguous, excerpts

    async def _privacy(self, turn, texts):
        if not any(texts):
            return
        if any(_unsafe(value) or "\x00" in value for value in texts if value):
            raise ReviewError(422, "unsafe_knowledge")
        await self.feedback._check_privacy(turn.session_id, texts)

    async def prepare(self, principal, payload):
        expert, turn, ticket = await self._open(principal, payload)
        key, scope = _scope(turn)
        previous = None
        editing = isinstance(payload, ComposeDraft)
        if editing and payload.previous:
            previous = await self._reference(principal, payload, payload.previous.draft_id, payload.previous, expert)
            if previous["consumed"]:
                raise ReviewError(409, "review_outdated")
        question = scope["question"]
        original = without_source_ids(turn.answer)
        proposal = ticket["proposed"] if ticket and payload.queue_version is not None else None
        content = payload.content.strip() if editing else ""
        warnings: list[str] = []
        await self._privacy(turn, [turn.query_origin, question, original, content, proposal or ""])
        ctx, key, vector, ambiguous, excerpts = await self._context(
            principal, turn, ticket, expert, scope, key, payload.queue_version, previous)
        excerpts = [_technical_excerpt(text) for text in excerpts]
        _guard(warnings, check_scope, question, scope["models"], content, original=original, excerpts=excerpts)
        prior = previous["answer"] if previous else None
        await self._privacy(turn, [ctx.current_answer or "", prior or "", *excerpts])
        if "confirmed_version" in scope:
            if not editing:
                ctx.question = question
            elif payload.queue_version is None and (
                    payload.confirmed_question != question or payload.confirmed_version != ctx.base_version):
                raise ReviewError(409, "review_outdated")
        if not editing:
            return ctx
        draft_id, token = await self.repo.reserve(
            principal, payload, expert, key, ctx.base_version, ambiguous, vector)
        if not draft_id:
            raise ReviewError(409, "review_outdated")
        output = await compose(self.provider, {
            "question": question, "models": scope["models"], "domain": scope["domain"], "original": original,
            "approved": ctx.current_answer, "sources": excerpts, "proposal": proposal,
            "previous": prior, payload.mode: content,
        })
        await self._privacy(turn, [output.answer, output.changes, output.clarification])
        if output.clarification:
            return Clarify(clarification=output.clarification)
        _guard(warnings, check_scope, question, scope["models"], output.answer, original=original, excerpts=excerpts)
        _guard(warnings, check_revision, prior or proposal or original, output.answer,
               content if payload.mode == "notes" else "")
        evidence = "\n".join([question, *scope["models"], original, proposal or "", ctx.current_answer or "",
                              prior or "", content, *excerpts])
        _guard(warnings, validate_facts, output.answer, evidence)
        digest = sha256(output.answer.encode()).hexdigest()
        revision = await self.repo.finish(draft_id, token, digest, output.answer)
        if not revision:
            raise ReviewError(409, "review_outdated")
        return DraftPreview(history_id=payload.history_id, draft_id=draft_id, revision=revision, digest=digest,
                            warnings=warnings, **ctx.model_dump(exclude={"question"}), **output.model_dump())

    async def cancel(self, principal, draft_id: UUID, payload: DraftAction):
        expert, _, _ = await self._open(principal, payload)
        row = await self._reference(principal, payload, draft_id, payload, expert)
        if not await self.repo.cancel(row):
            raise ReviewError(409, "review_outdated")
        return DraftCancelled()

    async def confirm(self, principal, draft_id: UUID, payload: DraftAction):
        expert, turn, _ = await self._open(principal, payload)
        row = await self._reference(principal, payload, draft_id, payload, expert)
        if row["consumed"]:
            result = await self._receipt(principal, payload, turn)
        else:
            try:
                result = await self._submit_confirmed_draft(principal, payload, row)
            except ReviewError as exc:
                if exc.code != "review_outdated":
                    raise
                # Có thể yêu cầu trùng đã xác nhận trong khi chờ kiểm tra riêng tư.
                await self.repo.rollback()
                row = await self._reference(principal, payload, draft_id, payload, expert)
                if not row["consumed"]:
                    raise
                _, turn, _ = await self._open(principal, payload)
                result = await self._receipt(principal, payload, turn)
        owner = None
        if result.status == "published":
            receipt = await self.reviews.published_receipt(principal.tenant_id, payload.history_id)
            if receipt:
                owner = receipt["approved_by"]
                result.answer = without_source_ids(receipt["answer"])
        return DraftResult(**result.model_dump(), approved_by=owner)

    async def _receipt(self, principal, payload, turn):
        ticket = await self.reviews.get(principal.tenant_id, payload.history_id)
        if not ticket:
            raise ReviewError(409, "review_outdated")
        return _result(ticket, turn)

    async def _submit_confirmed_draft(self, principal, payload, row):
        if row["generating"] or not row["answer"]:
            raise ReviewError(409, "review_outdated")
        if row["queued"]:
            # Chế độ nới: _decide tự lấy phiên bản mới nhất nếu phiếu đã được nâng trong lúc soạn.
            decision = WidgetDecision(user_id=payload.user_id, version=row["base_version"],
                                      decision="approve", correction=row["answer"])
            return await self.feedback.decide_widget(principal, payload.history_id, decision, draft=row)
        feedback = Feedback(user_id=payload.user_id, session_id=payload.session_id,
                            history_id=payload.history_id, action="edit", proposed=row["answer"])
        return await self.feedback.submit(principal, feedback, draft=row)
