import asyncio
import uuid
from collections.abc import AsyncGenerator
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.database import Base, get_db
from app.core.security import create_access_token, get_password_hash
from app.main import create_app
from app.models.user import User

# ---------------------------------------------------------------------------
# Use an in-memory SQLite database for tests (no PostgreSQL required)
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)

TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


# ---------------------------------------------------------------------------
# Event loop – one loop for the entire test session
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def event_loop():
    """Create a single event loop for the whole test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Database – create / drop tables once per session
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    """Create all ORM tables before the test session, drop them after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


# ---------------------------------------------------------------------------
# DB session – fresh session (with rollback) per test function
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session that is rolled back after each test.

    This guarantees test isolation without needing to recreate tables.
    """
    async with test_engine.connect() as conn:
        await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False)
        try:
            yield session
        finally:
            await session.close()
            await conn.rollback()


# ---------------------------------------------------------------------------
# FastAPI app with overridden DB dependency
# ---------------------------------------------------------------------------


@pytest.fixture()
def app(db_session: AsyncSession) -> FastAPI:
    """Return a FastAPI instance whose ``get_db`` dependency uses the test DB."""
    application = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    application.dependency_overrides[get_db] = override_get_db
    return application


# ---------------------------------------------------------------------------
# Async HTTP client
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def client(app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """Yield an ``AsyncClient`` bound to the test application."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac


# ---------------------------------------------------------------------------
# User factories
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture()
async def plain_user(db_session: AsyncSession) -> User:
    """Create and persist a regular (non-superuser) active user."""
    user = User(
        id=uuid.uuid4(),
        email="user@example.com",
        username="testuser",
        full_name="Test User",
        hashed_password=get_password_hash("Password1"),
        is_active=True,
        is_superuser=False,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture()
async def superuser(db_session: AsyncSession) -> User:
    """Create and persist a superuser account."""
    user = User(
        id=uuid.uuid4(),
        email="admin@example.com",
        username="admin",
        full_name="Admin User",
        hashed_password=get_password_hash("AdminPass1"),
        is_active=True,
        is_superuser=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture()
async def inactive_user(db_session: AsyncSession) -> User:
    """Create and persist a deactivated user account."""
    user = User(
        id=uuid.uuid4(),
        email="inactive@example.com",
        username="inactiveuser",
        full_name="Inactive User",
        hashed_password=get_password_hash("Password1"),
        is_active=False,
        is_superuser=False,
        is_verified=False,
    )
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Auth header helpers
# ---------------------------------------------------------------------------


def _make_auth_headers(user: User) -> dict[str, str]:
    """Build an ``Authorization: Bearer <token>`` header dict for *user*."""
    token = create_access_token(subject=str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def user_auth_headers(plain_user: User) -> dict[str, str]:
    """Return auth headers for the regular test user."""
    return _make_auth_headers(plain_user)


@pytest.fixture()
def superuser_auth_headers(superuser: User) -> dict[str, str]:
    """Return auth headers for the superuser test account."""
    return _make_auth_headers(superuser)


# ---------------------------------------------------------------------------
# Generic data factories
# ---------------------------------------------------------------------------


@pytest.fixture()
def user_create_payload() -> dict[str, Any]:
    """Return a valid ``UserCreate`` payload dict for use in POST requests."""
    return {
        "email": "newuser@example.com",
        "username": "newuser",
        "full_name": "New User",
        "password": "Str0ngPass",
        "is_active": True,
        "is_superuser": False,
    }
