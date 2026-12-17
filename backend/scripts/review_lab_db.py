"""PostgreSQL/pgvector dùng một lần cho kiểm thử và widget localhost."""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
import secrets
import subprocess
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app.db.models.history import ChatHistory
from app.db.models.session import ChatSession

SQL = Path(__file__).resolve().parents[1] / "sql"


@asynccontextmanager
async def postgres():
    password = secrets.token_hex(24)
    container = subprocess.check_output(
        ["docker", "run", "--pull=never", "--rm", "-d", "-p", "127.0.0.1::5432", "-e", "POSTGRES_PASSWORD",
         "pgvector/pgvector:pg16"], env={**os.environ, "POSTGRES_PASSWORD": password}, text=True).strip()
    try:
        port = subprocess.check_output(["docker", "port", container, "5432/tcp"], text=True).strip().split(":")[-1]
        engine = create_async_engine(f"postgresql+asyncpg://postgres:{password}@127.0.0.1:{int(port)}/postgres",
                                     hide_parameters=True)
        try:
            for attempt in range(80):
                try:
                    async with engine.connect() as conn:
                        await conn.execute(text("select 1"))
                    break
                except (OSError, ConnectionError, DBAPIError) as exc:
                    if isinstance(exc, DBAPIError) and getattr(exc.orig, "sqlstate", None) != "57P03":
                        raise
                    if attempt == 79:
                        raise
                    await asyncio.sleep(0.25)
            async with engine.begin() as conn:
                await conn.execute(text("create schema extensions"))
                for table in (ChatSession, ChatHistory):
                    await conn.run_sync(table.__table__.create)
                raw = (await conn.get_raw_connection()).driver_connection
                for script in ["doc_chunks_v2.sql", "crm_reviews.sql", "crm_reviews.sql",
                               "crm_review_lookups.sql", "crm_review_lookups.sql",
                               "crm_review_drafts.sql", "crm_review_drafts.sql"]:
                    ddl = (SQL / script).read_text(encoding="utf-8")
                    if script == "crm_review_drafts.sql":
                        # Chỉ container tạm dùng tenant thử và không có các role Supabase.
                        ddl = (ddl.replace("qs_crm_dev.", "public.").replace("'qs_crm_dev'", "'qs_technology'")
                               .replace("from public, anon, authenticated", "from public"))
                    await raw.execute(ddl)
            yield async_sessionmaker(engine, expire_on_commit=False)
        finally:
            await engine.dispose()
    finally:
        subprocess.run(["docker", "stop", "--time", "1", container], check=True, capture_output=True)
