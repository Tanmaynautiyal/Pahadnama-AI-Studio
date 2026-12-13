"""Shared pytest fixtures.

DB-backed tests use the configured DATABASE_URL (backend/.env) against the
real PostgreSQL instance. When the DB is unreachable, DB tests skip while
pure unit tests still run.
"""
import asyncio
import sys
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.database import AsyncSessionLocal, Base, engine
from app.main import app

# psycopg async requires SelectorEventLoop on Windows.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture(scope="session")
async def db_available() -> AsyncIterator[None]:
    """Ensure schema exists; skip DB-dependent tests when PostgreSQL is down."""
    if not (engine.url.database or "").startswith("tests"):
        pytest.fail("Tests require a dedicated PostgreSQL database named tests... .")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as exc:  # noqa: BLE001 - any failure means "no usable DB"
        pytest.skip(
            f"PostgreSQL not usable ({exc.__class__.__name__}) — set DATABASE_URL "
            "in backend/.env and run 'alembic upgrade head'",
            allow_module_level=True,
        )
    yield
    await engine.dispose()


@pytest.fixture
async def db_session() -> AsyncIterator:
    async with AsyncSessionLocal() as session:
        yield session
        await session.rollback()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """HTTP client bound to the FastAPI app (no network socket needed)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def api_prefix() -> str:
    return settings.API_V1_PREFIX


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """The auth rate limiter is process-global; reset it around every test."""
    from app.core.rate_limit import auth_limiter

    auth_limiter.reset()
    old_registration=settings.ALLOW_REGISTRATION
    settings.ALLOW_REGISTRATION=True
    yield
    settings.ALLOW_REGISTRATION=old_registration
    auth_limiter.reset()


@pytest.fixture
async def editor_headers(client: AsyncClient, api_prefix: str) -> dict[str, str]:
    """Register an editor account and return Authorization headers.

    The user is created through /auth/register, then promoted to editor
    directly in the DB (role assignment is an admin concern, not something
    a test should exercise indirectly).
    """
    import uuid

    from sqlalchemy import select

    from app.models.enums import UserRole
    from app.models.user import User

    email = f"editor-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        f"{api_prefix}/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Editor"},
    )
    assert resp.status_code == 201, resp.text
    access = resp.json()["data"]["tokens"]["access_token"]

    async with AsyncSessionLocal() as session:
        user = (
            await session.execute(select(User).where(User.email == email))
        ).scalar_one()
        user.role = UserRole.EDITOR
        await session.commit()

    return {"Authorization": f"Bearer {access}"}

