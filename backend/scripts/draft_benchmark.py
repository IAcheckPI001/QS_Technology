"""Đo D-022 trên PostgreSQL tạm, chỉ dữ liệu mẫu. --openai gọi API có phí."""
import argparse
import asyncio
from hashlib import sha256
import json
from math import ceil
import os
from statistics import median
from time import perf_counter
from uuid import uuid4

import httpx
from sqlalchemy import text

if __name__ == "__main__":
    os.environ.update(DATABASE_URL="postgresql+asyncpg://disabled@127.0.0.1:1/disabled", DATABASE_ECHO="false")

from app.core.config import settings
from app.core.pricing import cost_usd, price_for
from app.modules.chatbot.providers import openai
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository
from app.modules.chatbot.retrieval import Retriever, review_paraphrase
from app.util.embeddings import vector_literal
from scripts.review_lab_db import postgres
from scripts.review_lab import seed_catalog
from scripts.widget_lab import SampleProvider, widget_app
from tests.chatbot.test_chat_routes import _events
from tests.chatbot.test_retrieval import _request
from tests.learning_ai.test_crm_review_postgres import seed
from tests.learning_ai.test_review_drafts import Editor, ref


def report(group, **metrics):
    print(json.dumps(dict(group=group, **metrics), ensure_ascii=False), flush=True)


def latency(samples):
    if not samples:
        return {}
    return dict(n=len(samples), median_ms=round(median(samples), 2),
                p90_ms=round(sorted(samples)[ceil(len(samples)*.9)-1], 2),
                mean_ms=round(sum(samples)/len(samples), 2))


async def post(client, path, body):
    start = perf_counter()
    response = await client.post("/chat/crm/reviews" + path, json=body)
    return response.status_code, response.json(), (perf_counter()-start)*1000


async def confirm(client, turn, draft):
    proof = ref(draft)
    return await post(client, "/drafts/" + proof.pop("draft_id") + "/confirm", dict(turn, **proof))


EDITS = [
    ("quạt", "Vệ sinh quạt.", "Ngắt nguồn trước khi vệ sinh quạt.", "ngắt nguồn"),
    ("dao", "Kiểm tra dao.", "Kiểm tra đầu kẹp.", "đầu kẹp"),
    ("cáp", "Kiểm tra cáp.", "Kiểm tra đầu nối.", "đầu nối"),
    ("bộ nhớ", "Mở bộ nhớ.", "Chọn SAVE.", "save"),
    ("màn hình", "Mở màn hình.", "Chọn MENU.", "menu"),
]


async def live(factory, client, app, provider):
    app.state.review_editor = provider
    times, passed, saved = [], [], []
    for topic, body, extra, term in EDITS:
        question = f"Bảo trì {topic} F86 thế nào?"
        turn = await seed(factory, uuid4(), question=question, answer=body + " Dữ liệu mẫu.")
        prev = None
        for step, content in enumerate(("Thêm câu " + extra, "Bỏ câu Dữ liệu mẫu.", body + " " + extra)):
            code, row, ms = await post(client, "/drafts", dict(turn, mode="rewrite" if step == 2 else "notes",
                                        content=content, previous=ref(prev) if prev else None))
            times.append(ms)
            answer = row.get("answer", "")
            ok = (code == 200 and term in answer.casefold() and topic in answer.casefold()
                  and ("dữ liệu mẫu" in answer.casefold()) == (step == 0))
            passed.append(ok)
            report("edit", topic=topic, step=step, code=code, ok=ok, ms=round(ms), answer=answer)
            if "draft_id" in row:
                prev = row
        if prev and passed[-1]:
            code, row, ms = await confirm(client, turn, prev)
            if code == 200 and row.get("answer") == prev["answer"]:
                saved.append(ms)
    report("live", correct=sum(passed), draft=latency(times), save=latency(saved))


# 10 câu gốc, mỗi câu hai cách diễn đạt, một câu đổi điều kiện, một câu khác model.
SEARCH = [
    ("có hỗ trợ RTCP không", "có RTCP không", "có dùng được RTCP không", "có RTCP khi tiện không"),
    ("có hỗ trợ bù dao không", "có bù dao không", "có tính năng bù dao không", "có bù dao theo trục Z không"),
    ("có quản lý tuổi thọ dao không", "có hỗ trợ quản lý tuổi thọ dao không",
     "có chức năng quản lý tuổi thọ dao không", "có quản lý tuổi thọ dao theo thời gian không"),
    ("có truyền thông không", "có hỗ trợ truyền thông không", "có tính năng truyền thông không",
     "có truyền thông qua EtherCAT không"),
    ("có xem trước chương trình không", "có hỗ trợ xem trước chương trình không",
     "có chức năng xem trước chương trình không", "có xem trước chương trình khi gia công không"),
    ("kích thước bao nhiêu", "có kích thước tổng thể bao nhiêu", "kích thước là bao nhiêu",
     "kích thước màn hình bao nhiêu"),
    ("có màn hình cảm ứng không", "màn hình có cảm ứng không", "màn hình có hỗ trợ cảm ứng không",
     "có cảm ứng đa điểm không"),
    ("điện áp nguồn bao nhiêu", "dùng điện áp cấp nguồn bao nhiêu", "điện áp nguồn cấp là bao nhiêu",
     "điện áp nguồn 220 V được không"),
    ("chép file từ USB vào máy", "cách sao chép tệp từ USB vào bộ nhớ máy",
     "copy file từ USB sang máy", "chép file từ máy ra USB"),
    ("bù mòn dao trục X tính theo đường kính hay bán kính", "bù mòn dao theo trục X tính theo bán kính hay đường kính",
     "bù mòn dao X được tính theo đường kính hay bán kính", "bù mòn dao trục Z tính theo đường kính hay bán kính"),
]


async def retrieval(factory, client, app, provider, mode):
    groups = [[f"F54 {t}?" for t in topics] + [f"F86 {topics[0]}?"] for topics in SEARCH]
    questions = [q for group in groups for q in group]
    cache = dict(zip(questions, await provider.embed(questions), strict=True))

    async def replay(texts):
        return [cache[t] for t in texts]

    provider.embed = replay
    app.state.review_editor = Editor()
    search = Retriever(provider, DocChunkV2Repository(session_factory=factory))

    async def lookup(q):
        model = q.split()[0]
        req = _request(models=(model,))
        req.queries[0].query = q
        req.verified_tenant = "qs_technology"
        req.review_lookup = sha256(q.encode()).hexdigest()
        req.review_expand = review_paraphrase.allow_expansion(q, q, [model])
        start = perf_counter()
        hits = (await search.search([req])).hits
        return [h.content for h in hits if h.verified_key], (perf_counter()-start)*1000

    answers = []
    saves = []
    for group in groups:
        q = group[0]
        turn = await seed(factory, uuid4(), question=q, product_models=["F54"],
                          review_lookup=sha256(q.encode()).hexdigest(), answer="Kiểm tra tài liệu.")
        answer = "Ghi chú thử nghiệm về " + q[4:-1] + "."
        code, draft, _ = await post(client, "/drafts", dict(turn, mode="notes", content=answer))
        assert code == 200 and "draft_id" in draft, (q, code)
        assert not (await lookup(q))[0], q
        code, row, ms = await confirm(client, turn, draft)
        assert code == 200 and row["status"] == "published", (q, code, row.get("reason"))
        answers.append(answer)
        saves.append(ms)
    report("published", save=latency(saves))
    previous = len(groups)
    sizes = {"search": [10], "scale": [100, 1000, 10000, 50000], "diagnose": [10000]}
    for size in sizes[mode]:
        if size > previous:
            async with factory.begin() as db:
                await db.execute(text("""
                    insert into verified_answers(tenant_id,knowledge_key,version,review_id,question,answer,
                        product_models,domain,internal_only,sources,embedding,embedding_model)
                    select 'qs_technology', md5(i::text),1,(select history_id from crm_reviews limit 1),
                        'synthetic '||i,'sample',array['F54'],'technical_docs',false,'[]',
                        (array[sin(i),cos(i),i/50000.0] || array_fill(0.0,array[1533]))::vector, :model
                    from generate_series(cast(:start as int),cast(:size as int)) i
                """), dict(start=previous + 1, size=size, model=settings.embedding_model))
                await db.execute(text("analyze verified_answers"))
                storage = await db.scalar(text("select pg_total_relation_size('verified_answers')"))
            report("storage", size=size, mb=round(storage/1048576, 1))
        previous = size
        for group_name, cols in (("exact", [0]), ("paraphrase", [1, 2]), ("negative", [3, 4])):
            errors, samples, wrong = [], [], 0
            for i, group in enumerate(groups):
                for col in cols:
                    hits, ms = await lookup(group[col])
                    samples.append(ms)
                    expected = [] if col >= 3 else [answers[i]]
                    if hits != expected:
                        errors.append([i, col])
                        wrong += bool(hits)
            report(group_name, size=size, errors=errors, wrong=wrong, **latency(samples))
            if group_name == "paraphrase" and errors:
                # Chẩn đoán ngoài khoảng đo. +0 buộc sắp xếp chính xác thay vì dùng HNSW.
                async with factory() as db:
                    sql = """select question from verified_answers
                        where embedding is not null and embedding_model=:model and domain='technical_docs'
                          and product_models=array['F54'] and not internal_only and tenant_id='qs_technology'
                        order by (embedding <=> cast(cast(:vec as text) as vector))"""
                    for i, col in errors:
                        params = dict(vec=vector_literal(cache[groups[i][col]]), model=settings.embedding_model)
                        ranks = []
                        for tail in (" limit 8", "+0 limit 8"):
                            top = (await db.execute(text(sql + tail), params)).scalars().all()
                            ranks.append(top.index(groups[i][0])+1 if groups[i][0] in top else None)
                        report("diagnostic", size=size, case=[i, col], nearest_rank=ranks[0], exact_rank=ranks[1])


async def ordinary_chat():
    """Đo chi phí cờ trên đường chat bình thường. Provider xác định, không tính mạng và LLM."""
    settings.crm_chat_flow = "pipeline"
    provider = SampleProvider()
    samples = {False: [], True: []}
    async with postgres() as factory:
        await seed_catalog(factory, provider)
        app, key = widget_app(factory, provider)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1",
                                     headers={"Authorization": "Bearer " + key}) as client:
            for i in range(42):
                for enabled in (bool(i % 2), not bool(i % 2)):
                    settings.crm_review_drafts_enabled = enabled
                    start = perf_counter()
                    row = await client.post("/chat/crm", json={"user_id": "hieu",
                                            "message": {"text": "F86 có bao nhiêu trục?"}})
                    ms = (perf_counter()-start)*1000
                    assert row.status_code == 200 and _events(row.text)[-1][0] == "done"
                    assert "6 trục" in row.text
                    if i >= 2:
                        samples[enabled].append(ms)
    for enabled, times in samples.items():
        report("chat", drafts=enabled, **latency(times))


async def main(mode):
    settings.crm_review_enabled = settings.crm_review_drafts_enabled = True
    settings.crm_review_semantic_key_enabled = settings.crm_review_paraphrase_enabled = True
    settings.crm_review_preserve_query_enabled = settings.crm_review_conditions_enabled = True
    settings.crm_review_experts = {"qs_technology": frozenset({"expert", "other"})}
    if mode is None:
        return await ordinary_chat()
    assert settings.openai_api_key and settings.embedding_dimensions == 1536
    provider = openai.OpenAIProvider(settings.openai_api_key, settings.openai_model, settings.embedding_model,
                                     reasoning_effort=settings.openai_reasoning_effort or None,
                                     chat_api=settings.openai_api, tool_api=settings.openai_api)
    usage = []
    record = openai.record_usage

    def meter(entry):
        usage.append(entry)
        record(entry)

    openai.record_usage = meter
    try:
        async with postgres() as factory:
            app, key = widget_app(factory, provider)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1",
                                         headers={"Authorization": "Bearer " + key}) as client:
                if mode == "edits":
                    await live(factory, client, app, provider)
                else:
                    await retrieval(factory, client, app, provider, mode)
    finally:
        openai.record_usage = record
        await provider.close()
        for model in sorted({item.model for item in usage}):
            rows = [item for item in usage if item.model == model]
            price = price_for(model)
            report("usage", model=model, calls=len(rows), tokens_in=sum(i.input_tokens for i in rows),
                   tokens_out=sum(i.output_tokens for i in rows), estimated_usd=sum(
                       cost_usd(price, input_tokens=i.input_tokens, cached_input_tokens=i.cached_input_tokens,
                                output_tokens=i.output_tokens) for i in rows) if price else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openai", choices=["edits", "search", "scale", "diagnose"])
    asyncio.run(main(parser.parse_args().openai))
