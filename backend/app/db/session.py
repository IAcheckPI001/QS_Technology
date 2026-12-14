

# app/infrastructure/database/session.py

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from .engine import AsyncSessionFactory


async def get_chat_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Auth và resolve phiên trước SSE. Service tự commit, đóng phiên sẽ hủy phần còn dở."""
    async with AsyncSessionFactory() as session:
        yield session


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
