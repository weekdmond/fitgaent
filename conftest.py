import os

# Set required env vars before any app modules are imported during test collection
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("APP_KEY", "test")
os.environ.setdefault("APP_SECRET", "test")
os.environ.setdefault("ADZONE_ID", "test")

import pytest
import pytest_asyncio
from sqlalchemy import JSON, ARRAY
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from httpx import AsyncClient, ASGITransport

from database import Base, get_db
from main import app


def _patch_array_columns():
    """Replace ARRAY and JSONB columns with JSON for SQLite compatibility."""
    patched = []
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if isinstance(col.type, (ARRAY, JSONB)):
                patched.append((col, col.type))
                col.type = JSON()
    return patched


def _restore_array_columns(patched):
    for col, original_type in patched:
        col.type = original_type


@pytest_asyncio.fixture()
async def db_engine():
    """Create an in-memory SQLite async engine with all tables."""
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    patched = _patch_array_columns()
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        yield engine
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()
        _restore_array_columns(patched)


@pytest_asyncio.fixture()
async def db_session(db_engine):
    """Provide a real async DB session backed by SQLite."""
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture()
async def client(db_engine):
    """HTTP client with real DB dependency override."""
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
