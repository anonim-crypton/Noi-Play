from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def normalize_database_url(raw_url: str) -> str:
    """Normalize Railway/Neon/Supabase URLs so SQLAlchemy asyncpg/aiosqlite always parses them."""
    url = (raw_url or "").strip()
    if url.startswith("psql "):
        url = url[5:].strip()
    if (url.startswith("'") and url.endswith("'")) or (
        url.startswith('"') and url.endswith('"')
    ):
        url = url[1:-1].strip()
    if not url:
        return "sqlite+aiosqlite:///./game_hub.db"
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    if "postgresql+asyncpg://" in url:
        url = url.replace("sslmode=require", "ssl=require")
        url = url.replace("&channel_binding=require", "").replace(
            "?channel_binding=require&", "?"
        ).replace("?channel_binding=require", "")
    return url


def create_engine_from_url(database_url: str) -> AsyncEngine:
    """Create an async SQLAlchemy engine compatible with SQLite and PostgreSQL."""
    database_url = normalize_database_url(database_url)
    kwargs: dict[str, Any] = {"echo": False}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
    return create_async_engine(database_url, **kwargs)


_settings = get_settings()
engine: AsyncEngine = create_engine_from_url(_settings.database_url)
async_session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create all database tables if they do not exist."""
    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db(target_engine: AsyncEngine | None = None) -> None:
    """Dispose the database engine connection pool."""
    eng = target_engine or engine
    await eng.dispose()
