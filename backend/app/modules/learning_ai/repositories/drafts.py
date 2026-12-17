"""Nháp bị cô lập khỏi index. Khi xác nhận, consume và xuất bản dùng cùng transaction."""
import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings


def _ttl_minutes() -> int:
    # Chế độ nới (CRM_REVIEW_DRAFT_RELAXED): nháp chưa lưu giữ 7 ngày thay cho 30 phút.
    return 7 * 24 * 60 if settings.crm_review_draft_relaxed else 30


class DraftRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def rollback(self):
        await self.db.rollback()

    async def purge(self):
        await self.db.execute(text("delete from crm_review_drafts where expires_at <= clock_timestamp()"))
        await self.db.commit()

    async def find(self, principal, payload, draft_id):
        return (await self.db.execute(text("""
            select * from crm_review_drafts where tenant_id=:tenant and actor=:actor
              and history_id=:history and queued=:queued and draft_id=:id and expires_at>clock_timestamp()
        """), dict(tenant=principal.tenant_id, actor=principal.acting_user_id, history=payload.history_id,
                   queued=payload.queue_version is not None, id=draft_id))).mappings().one_or_none()

    async def reserve(self, principal, payload, expert, key, base, ambiguous, vector):
        token = uuid4()
        if payload.previous:
            ref = payload.previous
            stmt = """
                update crm_review_drafts set generating=:token
                where draft_id=:id and revision=:rev and digest=:digest and not consumed
                  and expires_at>clock_timestamp() returning draft_id
            """
            params = dict(id=ref.draft_id, rev=ref.revision, digest=ref.digest)
        else:
            stmt = """
                insert into crm_review_drafts
                    (draft_id,tenant_id,actor,history_id,queued,expert,knowledge_key,base_version,
                     ambiguous,vector_json,generating,expires_at)
                values (:id,:tenant,:actor,:history,:queued,:expert,:key,:base,:ambiguous,
                        cast(:vector as jsonb),:token,clock_timestamp()+make_interval(mins => :ttl))
                on conflict (tenant_id,actor,history_id,queued) do update
                set draft_id=excluded.draft_id, generating=excluded.generating, revision=0,
                    digest=null, answer=null, vector_json=excluded.vector_json, expert=excluded.expert,
                    knowledge_key=excluded.knowledge_key, base_version=excluded.base_version,
                    ambiguous=excluded.ambiguous, expires_at=excluded.expires_at
                where not crm_review_drafts.consumed returning draft_id
            """
            params = dict(id=uuid4(), tenant=principal.tenant_id, actor=principal.acting_user_id,
                          history=payload.history_id, queued=payload.queue_version is not None,
                          expert=expert, key=key, base=base, ambiguous=ambiguous, vector=json.dumps(vector),
                          ttl=_ttl_minutes())
        draft_id = (await self.db.execute(text(stmt), dict(params, token=token))).scalar_one_or_none()
        await self.db.commit()
        return draft_id, token

    async def finish(self, draft_id, token, digest, answer):
        revision = (await self.db.execute(text("""
            update crm_review_drafts set revision=revision+1, answer=:answer, digest=:digest,
                expires_at=clock_timestamp()+make_interval(mins => :ttl), generating=null
            where draft_id=:id and generating=:token and expires_at>clock_timestamp()
            returning revision
        """), dict(id=draft_id, token=token, digest=digest, answer=answer, ttl=_ttl_minutes()))).scalar_one_or_none()
        await self.db.commit()
        return revision

    async def cancel(self, row):
        deleted = await self.db.execute(text("""
            delete from crm_review_drafts where draft_id=:id and revision=:revision and not consumed
        """), dict(id=row["draft_id"], revision=row["revision"]))
        await self.db.commit()
        return deleted.rowcount == 1

    async def consume(self, row):
        changed = await self.db.execute(text("""
            update crm_review_drafts set consumed=true, answer=null, vector_json=null
            where draft_id=:id and revision=:revision and digest=:digest and generating is null
              and not consumed and expires_at>clock_timestamp()
        """), dict(id=row["draft_id"], revision=row["revision"], digest=row["digest"]))
        return changed.rowcount == 1

    async def excerpts(self, refs, internal):
        return (await self.db.execute(text("""
            select left(d.content,900) from jsonb_array_elements(cast(:refs as jsonb))
                with ordinality as src(ref,ord)
            join public.doc_chunks_v2 d on d.doc_id=ref->>'doc_id' and d.chunk_key=ref->>'key'
                and d.doc_version=ref->>'version' and d.content_hash=ref->>'hash'
            where d.review_status='approved' and d.is_active
              and (d.audience='public' or (:internal and d.audience='internal'))
            order by src.ord limit 5
        """), dict(refs=json.dumps(refs), internal=internal))).scalars().all()
