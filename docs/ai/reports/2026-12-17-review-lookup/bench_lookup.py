"""Đo riêng phép chọn khóa trong PostgreSQL tạm. In CSV ra stdout, không nhận DSN."""
import asyncio
import csv
import math
import os
import random
import statistics
import sys
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "backend"))
os.environ["APP_ENV_FILE"] = ""
os.environ["DATABASE_URL"] = "postgresql+asyncpg://test:test@localhost:5432/test"

from app.modules.chatbot.repositories.review_keys import REVIEW_KEYS_SQL
from app.modules.chatbot.retrieval.review_lookup import _axis_hash, candidate_keys, scoped_lookup
from app.util.knowledge_key import knowledge_key
from scripts.review_lab_db import postgres
from tests.learning_ai.test_crm_review_postgres import seed


QUESTION = "F86 có bao nhiêu trục?"
SCOPE = ("product_catalog", ["F86"], False)
KEY = knowledge_key(QUESTION, *SCOPE)
DIGEST = scoped_lookup(_axis_hash("F86"), *SCOPE)
EXACT = "select knowledge_key from verified_answers where tenant_id=:tenant and knowledge_key=:key"


def cases():
    yield "exact_off", text(EXACT), dict(tenant="lab", key=KEY)
    for name, query, digest in (
        ("exact_on", QUESTION, None),
        ("alias", "khác câu viết lại", DIGEST),
        ("legacy", "F86 mấy trục?", DIGEST),
        ("miss", "không có bản duyệt", "a" * 64),
    ):
        yield name, text(REVIEW_KEYS_SQL), dict(
            tenant="lab", domain=SCOPE[0], verified_models=SCOPE[1], internal=False,
            keys=candidate_keys(query, *SCOPE, digest), lookup=digest,
        )


async def grow(db, rid, previous, size):
    await db.execute(text("""
        insert into verified_answers(tenant_id,knowledge_key,version,review_id,question,answer,
                                    product_models,domain,internal_only,sources)
        select 'lab', case when i=1 then :key else repeat(md5(i::text),2) end, 1, :rid,
               case when i=1 then :q else 'synthetic '||i end, 'sample', array['F86'],
               'product_catalog', false, '[]'
        from generate_series(cast(:start as int),cast(:size as int)) i
    """), dict(key=KEY, rid=rid, q=QUESTION, start=previous+1, size=size))
    start = perf_counter()
    result = await db.execute(text("""
        insert into crm_review_lookups(tenant_id,lookup_hash,knowledge_key)
        select tenant_id, case when knowledge_key=:key then :digest else repeat(md5(knowledge_key),2) end,
               knowledge_key from verified_answers where id > :previous
    """), dict(key=KEY, digest=DIGEST, previous=previous))
    write_ms = (perf_counter() - start) * 1000
    assert result.rowcount == size - previous
    await db.execute(text("analyze verified_answers"))
    await db.execute(text("analyze crm_review_lookups"))
    mb = await db.scalar(text("select pg_total_relation_size('crm_review_lookups')/1048576.0"))
    return round(write_ms, 2), round(mb, 2)


async def main():
    rng = random.Random(17)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["size", "inserted", "bind_batch_ms", "lookup_mb", "path", "n",
                     "correct", "p50_ms", "p90_ms", "p95_ms", "max_ms"])
    async with postgres() as factory:
        rid = (await seed(factory, uuid4(), tenant="lab"))["history_id"]
        async with factory.begin() as db:
            await db.execute(text("""
                insert into crm_reviews(history_id,tenant_id,sender_id,action,status,knowledge_key,
                                        base_version,published_version)
                values(:rid,'lab','staff','confirm','published',:key,0,1)
            """), dict(rid=rid, key=KEY))
        previous = 0
        scenarios = list(cases())
        for size in (100, 1000, 5000, 10000, 25000, 50000):
            async with factory.begin() as db:
                batch, mb = await grow(db, rid, previous, size)
                samples = {name: [] for name, _, _ in scenarios}
                for i in range(55):
                    rng.shuffle(scenarios)
                    for name, sql, params in scenarios:
                        start = perf_counter()
                        result = (await db.execute(sql, params)).scalars().all()
                        elapsed = (perf_counter() - start) * 1000
                        assert result == ([] if name == "miss" else [KEY])
                        if i >= 5:
                            samples[name].append(elapsed)
                for name in sorted(samples):
                    rows = sorted(samples[name])
                    values = [statistics.median(rows)] + [rows[math.ceil(len(rows)*p)-1] for p in (.9, .95, 1)]
                    writer.writerow([size, size - previous, batch, mb, name, len(rows), len(rows),
                                     *[round(n, 2) for n in values]])
            previous = size


if __name__ == "__main__":
    asyncio.run(main())
