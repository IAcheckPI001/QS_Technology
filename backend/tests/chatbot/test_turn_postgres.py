"""Kiểm tra tùy chọn trên cluster tạm, không đọc/cập nhật DB của môi trường chạy."""
import asyncio
import os
import secrets
import socket
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db import session
from app.db.models.history import ChatHistory
from app.db.models.session import ChatSession
from app.modules.chatbot import dependencies
from app.modules.chatbot.repositories.history_repository import HistoryRepository
from app.modules.chatbot.routers.chat import router
from tests.chatbot.builders import make_principal
from tests.chatbot.test_chat_history import FakeProvider
from tests.chatbot.test_chat_routes import BODY, _events


@pytest.fixture
def postgres():
    if not os.getenv("QS_TEST_PG_BIN"):
        pytest.skip("Đặt QS_TEST_PG_BIN trỏ tới bin của PostgreSQL để tạo cluster tạm")
    with TemporaryDirectory(prefix="qs-turn-") as root:
        yield from _cluster(Path(root))


def _cluster(tmp_path):
    bin_dir = Path(os.environ["QS_TEST_PG_BIN"]).resolve(strict=True)
    data = tmp_path / "pgdata"
    password = secrets.token_hex(24)
    pwfile = tmp_path / "init-password"
    pwfile.write_text(password, encoding="ascii")
    try:
        subprocess.run([bin_dir / "initdb", "-D", data, "-U", "turn_test", "--auth=scram-sha-256",
                        "--pwfile", pwfile, "--no-locale", "-E", "UTF8", "--no-sync"], check=True)
    finally:
        pwfile.unlink()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    ctl = [bin_dir / "pg_ctl", "-D", data, "-w", "-t", "20"]
    subprocess.run([*ctl, "start", "-l", tmp_path / "pg.log", "-o", f"-h 127.0.0.1 -p {port}"], check=True)
    try:
        yield URL.create("postgresql+asyncpg", "turn_test", password, "127.0.0.1", port, database="postgres")
    finally:
        subprocess.run([*ctl, "stop", "-m", "fast"], check=True)


def test_concurrent_turn_and_deferred_commit_failure(postgres, monkeypatch):
    async def scenario():
        engine = create_async_engine(postgres, pool_size=2, max_overflow=0, pool_timeout=3)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        monkeypatch.setattr(session, "AsyncSessionFactory", factory)
        try:
            async with engine.begin() as db:
                await db.run_sync(ChatSession.__table__.create)
                await db.run_sync(ChatHistory.__table__.create)
                # Chỉ lỗi khi commit, INSERT/flush thành công.
                await db.execute(text("""CREATE FUNCTION reject_test_turn() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN IF NEW.answer = 'reject' THEN RAISE EXCEPTION 'commit failed'; END IF;
                    RETURN NEW; END $$"""))
                await db.execute(text("""CREATE CONSTRAINT TRIGGER reject_test_turn AFTER INSERT ON chat_history
                    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reject_test_turn()"""))
            app = FastAPI()
            app.include_router(router)
            app.dependency_overrides[dependencies.get_website_principal] = make_principal
            app.state.chatbot_provider = FakeProvider(["ok"])
            observed = []

            async def observe(scope, receive, send):
                async def track(message):
                    if message.get("body", b"").startswith(b"event: done"):
                        _, done = _events(message["body"].decode())[0]
                        sid = UUID(done["session_id"])
                        async with factory() as other:
                            row = await HistoryRepository(other).get_turn(
                                session_id=sid, history_id=UUID(done["history_id"]),
                            )
                            observed.append(row.status)
                            assert (await other.get(ChatSession, sid)).turn_lease_until is not None
                    await send(message)
                await app(scope, receive, track)

            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=observe), base_url="http://test") as client:
                path = "/chat/website"
                first = await client.post(path, json=BODY)
                sid = first.headers["x-session-id"]
                body = {**BODY, "session_id": sid}
                assert observed == ["completed"]
                entered, resume = asyncio.Event(), asyncio.Event()

                class SlowProvider(FakeProvider):
                    async def stream_chat(self, messages):
                        entered.set()
                        await asyncio.wait_for(resume.wait(), 5)
                        yield "second"

                app.state.chatbot_provider = SlowProvider()
                pending = asyncio.create_task(client.post(path, json=body))
                await asyncio.wait_for(entered.wait(), 5)
                try:
                    busy = await client.post(path, json=body)
                    assert busy.status_code == 409 and busy.json()["detail"]["code"] == "session_busy"
                finally:
                    resume.set()
                    await pending
                app.state.chatbot_provider = FakeProvider(["reject"])
                failure = await client.post(path, json=body)
                assert [name for name, _ in _events(failure.text)] == ["delta", "error"]
                app.state.chatbot_provider = FakeProvider(["next"])
                await client.post(path, json=body)
                assert observed == ["completed"] * 3
                async with factory() as other:
                    rows = await HistoryRepository(other).list_for_context(session_id=UUID(sid))
                    assert [row.answer for row in rows] == ["ok", "second", "next"]
                    assert (await other.get(ChatSession, UUID(sid))).turn_lease_until is None
        finally:
            await engine.dispose()

    asyncio.run(scenario())
