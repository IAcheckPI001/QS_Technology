"""Các thao tác của một phản hồi dùng chung transaction của request, không giữ lease chat."""
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.util.embeddings import vector_literal
from app.modules.chatbot.repositories.review_keys import REVIEW_KEYS_SQL


_CURRENT_COLUMNS = """
    version, answer, sources, internal_only, domain, product_models, question, approved_by,
    review_sources_valid(sources,case when internal_only then array['public','internal'] else array['public'] end) as valid
"""


# Lượt giữ nguyên phiên bản có thể chứa đề xuất khác cách trình bày. Truy về đúng
# lượt đã xuất bản phiên bản đó, kể cả khi verified_answers đã được nâng phiên bản.
_RECEIPT = """
    left join verified_answers v on v.tenant_id=r.tenant_id and v.knowledge_key=r.knowledge_key
                                and v.version=r.published_version
    left join crm_reviews origin on v.version is null and origin.tenant_id=r.tenant_id
          and origin.knowledge_key=r.knowledge_key and origin.published_version=r.published_version
          and origin.base_version < origin.published_version
    left join chat_history original on original.id=origin.history_id
"""
_ANSWER = "coalesce(v.answer,origin.correction,origin.proposed,original.answer,r.correction,r.proposed,h.answer)"


class ReviewRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def commit(self):
        await self.db.commit()

    async def get(self, tenant: str, history_id: UUID, *, lock: bool = False):
        stmt = "select * from crm_reviews where history_id=:id and tenant_id=:tenant"
        if lock:
            stmt += " for update"
        return (await self.db.execute(text(stmt), {"id": history_id, "tenant": tenant})).mappings().one_or_none()

    async def submit(self, *, tenant, history_id, sender, action, proposed, key, base, route, reason):
        # Cùng một lượt ở hai tab chỉ có một hàng. Sau ON CONFLICT đọc lại bằng statement mới.
        await self.db.execute(text("""
            insert into crm_reviews(history_id,tenant_id,sender_id,action,proposed,knowledge_key,base_version,status,
                                    review_route,review_reason)
            values (:id,:tenant,:sender,:action,:proposed,:key,:base,'pending',:route,:reason)
            on conflict (history_id) do nothing
        """), dict(id=history_id, tenant=tenant, sender=sender, action=action, proposed=proposed, key=key, base=base,
                   route=route, reason=reason))
        return await self.get(tenant, history_id, lock=True)

    async def current(self, tenant, key):
        return (await self.db.execute(text(f"""
            select {_CURRENT_COLUMNS} from verified_answers where tenant_id=:tenant and knowledge_key=:key
        """), dict(tenant=tenant, key=key))).mappings().one_or_none()

    async def matching_keys(self, tenant, *, domain, models, internal, keys, lookups):
        return (await self.db.execute(text(REVIEW_KEYS_SQL), dict(
            tenant=tenant, domain=domain, verified_models=models, internal=internal,
            keys=keys, lookups=lookups))).scalars().all()

    async def bind_lookup(self, tenant, lookup, key) -> bool:
        # Lượt ghi đồng thời không được chuyển ánh xạ sang bản khác.
        await self.db.execute(text("""
            insert into crm_review_lookups(tenant_id,lookup_hash,knowledge_key)
            values(:tenant,:lookup,:key) on conflict (tenant_id, lookup_hash) do nothing
        """), dict(tenant=tenant, lookup=lookup, key=key))
        return await self.db.scalar(text("""
            select knowledge_key=:key from crm_review_lookups
            where tenant_id=:tenant and lookup_hash=:lookup
        """), dict(tenant=tenant, lookup=lookup, key=key))

    async def nearest(self, *, tenant, domain, models, internal, embedding, model, minimum):
        # Cùng điều kiện với nhánh tìm gần của retrieval (doc_chunk_v2_repository._WIDGET_MATCH), kể cả hàng đã mất
        # hiệu lực nguồn: gộp vào hàng cũ thay vì tạo hàng thứ hai cùng ý.
        return (await self.db.execute(text(f"""
            select * from (
                select {_CURRENT_COLUMNS}, knowledge_key,
                       1-(embedding <=> cast(cast(:embedding as text) as vector)) as similarity
                from verified_answers
                where tenant_id=:tenant and domain=:domain and product_models=cast(:models as text[])
                  and internal_only=:internal and embedding is not null and embedding_model=:model
                order by embedding <=> cast(cast(:embedding as text) as vector) limit 8
            ) near where similarity>=:minimum
        """), dict(tenant=tenant, domain=domain, models=models, internal=internal, model=model, minimum=minimum,
                   embedding=vector_literal(embedding)))).mappings().all()

    async def sources_valid(self, sources, internal) -> bool:
        return bool(await self.db.scalar(text("""
            select review_sources_valid(cast(:sources as jsonb),case when :internal then array['public','internal']
                                                                     else array['public'] end)
        """), dict(sources=json.dumps(sources), internal=internal)))

    async def escalate(self, row, *, reason, base, key=None):
        # Không xuất bản được trực tiếp: vào hàng chờ chuyên gia, gửi lại từ đầu với mốc phiên bản mới.
        return (await self.db.execute(text("""
            update crm_reviews set review_route='expert',review_reason=:reason,base_version=:base,
                   knowledge_key=coalesce(:key,knowledge_key),delivered_at=null,attempts=0,next_attempt_at=now()
            where history_id=:id and status='pending' returning *
        """), dict(id=row["history_id"], reason=reason, base=base, key=key))).mappings().one()

    async def published_receipt(self, tenant, history_id):
        return (await self.db.execute(text(f"""
            select {_ANSWER} as answer,v.approved_by
            from crm_reviews r join chat_history h on h.id=r.history_id
            {_RECEIPT}
            where r.tenant_id=:tenant and r.history_id=:id and r.status='published'
        """), dict(tenant=tenant, id=history_id))).mappings().one_or_none()

    async def updates(self, tenant, session_id, ids, *, drafts=False):
        return (await self.db.execute(text(f"""
            select r.history_id,r.status,r.published_version as version,
                   case when :drafts and r.status='published' then v.approved_by end as approved_by,
                   case when r.status in ('pending','conflict') then r.review_reason end as reason,
                   case when r.status='published' then
                       case when :drafts then {_ANSWER} else coalesce(r.correction,r.proposed,h.answer) end
                   end as answer,
                   case when :restore then h.query_origin end as question,
                   case when :restore then h.answer end as original
            from crm_reviews r join chat_history h on h.id=r.history_id
            {_RECEIPT}
            where r.tenant_id=:tenant and h.session_id=:session and h.channel='crm'
              and (:restore or r.history_id=any(cast(:ids as uuid[])))
            order by h.created_at desc,h.id desc limit :bound
        """), dict(tenant=tenant, session=session_id, ids=ids, restore=not ids, bound=len(ids) or 20,
                   drafts=drafts))).mappings().all()

    async def publish(self, row, *, question, answer, domain, models, internal, sources, approved_by,
                      embedding=None, model=None):
        params = dict(tenant=row["tenant_id"], key=row["knowledge_key"], base=row["base_version"],
                      id=row["history_id"], question=question, answer=answer, domain=domain, models=models,
                      internal=internal, sources=json.dumps(sources), approved_by=approved_by,
                      embedding=vector_literal(embedding) if embedding else None, model=model if embedding else None)
        # Không upsert vô điều kiện. Bản đã thay đổi kể từ lúc hỏi không được ghi đè.
        if row["base_version"] == 0:
            stmt = """
                insert into verified_answers(tenant_id,knowledge_key,version,review_id,question,answer,
                                             product_models,domain,internal_only,sources,approved_by,
                                             embedding,embedding_model)
                select :tenant,:key,1,:id,:question,:answer,:models,:domain,:internal,cast(:sources as jsonb),
                       :approved_by,cast(cast(:embedding as text) as vector),:model
                where review_sources_valid(cast(:sources as jsonb),case when :internal then array['public','internal']
                                                                         else array['public'] end)
                on conflict (tenant_id,knowledge_key) do nothing returning version
            """
        else:
            # Câu hỏi giữ nguyên nên giữ vector của hàng.
            stmt = """
                update verified_answers set version=version+1,review_id=:id,answer=:answer,approved_by=:approved_by,
                    sources=cast(:sources as jsonb),updated_at=now()
                where tenant_id=:tenant and knowledge_key=:key and version=:base
                    and internal_only=:internal and domain=:domain and product_models=:models
                    and review_sources_valid(cast(:sources as jsonb),case when :internal then array['public','internal']
                                                                           else array['public'] end)
                returning version
            """
        return (await self.db.execute(text(stmt), params)).scalar_one_or_none()

    async def resolve(self, row, *, status, actor, correction, version=None, reason=None):
        return (await self.db.execute(text("""
            update crm_reviews set status=:status,reviewer_id=:actor,correction=:correction,
                   published_version=:version,review_reason=coalesce(:reason,review_reason),resolved_at=now()
            where history_id=:id and status='pending' returning *
        """), dict(id=row["history_id"], status=status, actor=actor,
                   correction=correction, version=version, reason=reason))).mappings().one()

    async def pending(self, tenant: str):
        # Trả đúng phiên bản của nội dung đang hiển thị, không dùng mốc cũ lúc tạo ticket.
        return (await self.db.execute(text("""
            select r.history_id,r.sender_id,r.created_at,
                   coalesce(h.retrieval_snapshot->>'review_question', h.query_origin) as question,h.answer as original,
                   r.proposed,r.review_reason as reason,v.answer as current_answer,coalesce(v.version,0) as base_version
            from crm_reviews r join chat_history h on h.id=r.history_id
            left join verified_answers v on v.tenant_id=r.tenant_id and v.knowledge_key=r.knowledge_key
            where r.tenant_id=:tenant and r.review_route='expert' and r.status='pending'
              and h.channel='crm' and h.origin='live' and h.status='completed'
            order by r.created_at,r.history_id limit 100
        """), dict(tenant=tenant))).mappings().all()

    async def claim(self, *, widget_tenants=()):
        # SKIP LOCKED phân việc cho nhiều worker. Commit trước khi gọi mạng.
        return (await self.db.execute(text("""
            with ticket as (
                select history_id from crm_reviews
                where status='pending' and delivered_at is null and next_attempt_at<=now()
                  and attempts<8 and review_route='expert'
                  and tenant_id <> all(cast(:widget_tenants as text[]))
                order by next_attempt_at, history_id limit 1 for update skip locked
            )
            , shown as (
                select t.history_id, v.version, v.answer from ticket t join crm_reviews c on c.history_id=t.history_id
                left join verified_answers v on v.tenant_id=c.tenant_id and v.knowledge_key=c.knowledge_key
            )
            -- Mốc phiên bản là bản chuyên gia sắp xem, để quyết định so đúng với nội dung đã gửi.
            update crm_reviews r set attempts=attempts+1,base_version=coalesce(s.version,0),
                next_attempt_at=now()+make_interval(secs=>least(3600,30*(1<<r.attempts)))
            from ticket t, chat_history h, shown s
            where r.history_id=t.history_id and h.id=t.history_id and s.history_id=t.history_id
            returning r.history_id as request_id, r.sender_id, r.proposed, r.created_at,
                      h.model, h.query_origin as question, h.answer, r.review_reason as reason,
                      s.answer as current_answer, coalesce(s.version,0) as current_version
        """), {"widget_tenants": list(widget_tenants)})).mappings().one_or_none()

    async def delivered(self, history_id):
        await self.db.execute(text("""
            update crm_reviews set delivered_at=now() where history_id=:id and delivered_at is null
        """), dict(id=history_id))

    async def claim_embeddings(self):
        return (await self.db.execute(text("""
            with batch as (
                select id from verified_answers where embedding is null and embed_after<=now() and embed_attempts<8
                order by embed_after,id limit 32 for update skip locked
            )
            update verified_answers v set embed_attempts=v.embed_attempts+1,
                embed_after=now()+make_interval(secs=>least(3600,60*(1<<v.embed_attempts)))
            from batch b where v.id=b.id returning v.id,v.question,v.embed_after
        """))).mappings().all()

    async def save_embeddings(self, rows, vectors, model):
        # Chỉ embed câu hỏi bất biến. Worker hết lease không được ghi đè kết quả worker sau.
        await self.db.execute(text("""
            update verified_answers set embedding=cast(cast(:vector as text) as vector),embedding_model=:model,
                embed_attempts=0, embed_after=now()
            where id=:id and embedding is null and embed_after=:lease
        """), [dict(id=r["id"], vector=vector_literal(vectors[r["question"]]), model=model,
                    lease=r["embed_after"]) for r in rows])

    async def turn_for_review(self, tenant, history_id):
        from app.modules.chatbot.repositories.history_repository import HistoryRepository

        session = (await self.db.execute(text("""
            select h.session_id from crm_reviews r join chat_history h on h.id=r.history_id
            where r.history_id=:id and r.tenant_id=:tenant
        """), dict(id=history_id, tenant=tenant))).scalar_one()
        return await HistoryRepository(self.db).get_turn(session_id=session, history_id=history_id)
