"""Ma'lumotlar bazasi ulanishi (web va bot bitta bazadan foydalanadi)."""
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings


def _normalize(url: str) -> str:
    """Render/Railway beradigan postgres:// URL'ni asyncpg drayveriga moslaydi."""
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://"):]
    return url


engine = create_async_engine(_normalize(settings.DATABASE_URL), pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: har so'rov uchun alohida sessiya."""
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """Jadvallarni yaratadi (kichik loyiha uchun alembic o'rniga)."""
    from . import models  # noqa: F401  (modellar ro'yxatdan o'tishi uchun)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
