"""Các giao dịch ngắn của một lượt chat, độc lập với vòng đời dependency HTTP."""

import asyncio
import logging
from collections.abc import Callable
from uuid import UUID

import anyio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tracing import set_root, span
from app.db.models.history import ChatHistory
from app.modules.chatbot.repositories.history_repository import HistoryRepository
from app.modules.chatbot.repositories.session_factory import SessionFactoryMixin

logger = logging.getLogger(__name__)


class HistoryWriteFailed(Exception):
    """Không xác nhận được bản ghi. Không đưa lỗi SQL hoặc tham số vào log SSE."""


class TurnHistory(SessionFactoryMixin):
    def __init__(self, session_factory: Callable[[], AsyncSession] | None = None) -> None:
        self._session_factory = session_factory

    async def list_for_context(self, *, session_id: UUID, limit: int | None = None) -> list[ChatHistory]:
        async with self._session() as db:
            return await HistoryRepository(db).list_for_context(session_id=session_id, limit=limit)

    async def create(self, *, session_id: UUID, history_id: UUID, status: str, **fields) -> None:
        """Một khi đã chọn trạng thái cuối, đợi ghi xong trước khi cho phép nhả lease."""
        with anyio.CancelScope(shield=True):
            # pump SSE có thể gọi task.cancel() trực tiếp, ngoài cancel scope của Starlette.
            write = asyncio.create_task(self._write(session_id, history_id, status, fields))
            try:
                await asyncio.shield(write)
            except asyncio.CancelledError:
                try:
                    await write
                except HistoryWriteFailed:
                    pass  # _write đã ghi log. Giữ nguyên tín hiệu ngắt kết nối.
                raise

    async def _write(self, session_id: UUID, history_id: UUID, status: str, fields: dict) -> None:
        committing = False
        try:
            async with self._session() as db:
                await HistoryRepository(db).create(
                    session_id=session_id, history_id=history_id, status=status, **fields,
                )
                committing = True
                await db.commit()
        except Exception as error:
            # AsyncSession.__aexit__ đóng/rollback trước khi mở connection kiểm tra.
            # Mất ACK sau COMMIT: chỉ đọc lại, tuyệt đối không INSERT lần hai.
            if committing and await self._confirmed(session_id, history_id, status):
                set_root(history_commit_recovered=True)
                return
            set_root(history_status="write_failed")
            logger.error("chat history write failed history_id=%s phase=%s error_type=%s",
                         history_id, "commit" if committing else "insert", type(error).__name__)
            raise HistoryWriteFailed() from None

    async def _confirmed(self, session_id: UUID, history_id: UUID, status: str) -> bool:
        try:
            with span("history.verify", "db"):
                async with self._session() as db:
                    row = await HistoryRepository(db).get_turn(session_id=session_id, history_id=history_id)
                    return row is not None and row.status == status
        except Exception as error:
            logger.warning("chat history verification failed history_id=%s error_type=%s",
                           history_id, type(error).__name__)
            return False
