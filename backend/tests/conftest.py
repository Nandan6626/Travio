from collections.abc import AsyncGenerator
import time
from types import SimpleNamespace
import uuid
from cryptography.hazmat.primitives.asymmetric import ec
import httpx
from httpx import ASGITransport
import jwt
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core import security
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app

TEST_SUPABASE_URL = "https://test.supabase.co"
TEST_ISSUER = f"{TEST_SUPABASE_URL}/auth/v1"
TEST_KID = "test-kid"

_TEST_EC_PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())
_TEST_EC_PUBLIC_KEY = _TEST_EC_PRIVATE_KEY.public_key()

test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    poolclass=StaticPool,
    connect_args={"check_same_thread": False},
)


def enable_sqlite_foreign_keys(engine) -> None:
    """Ensure SQLite enforces foreign keys and ON DELETE CASCADE per connection."""

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


enable_sqlite_foreign_keys(test_engine)

TestSessionLocal = async_sessionmaker(
    test_engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


@pytest.fixture(autouse=True)
def test_auth_environment(monkeypatch: pytest.MonkeyPatch):
    """Isolate auth settings and JWKS lookup from local .env and network."""
    monkeypatch.setenv("SUPABASE_URL", TEST_SUPABASE_URL)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
    get_settings.cache_clear()

    class StubJWKSClient:
        def get_signing_key_from_jwt(self, token: str):
            header = jwt.get_unverified_header(token)
            if header.get("kid") != TEST_KID:
                raise jwt.PyJWKClientError("Unknown key id")
            return SimpleNamespace(key=_TEST_EC_PUBLIC_KEY)

    monkeypatch.setattr(
        security,
        "_get_jwks_client",
        lambda _jwks_url: StubJWKSClient(),
    )
    yield
    get_settings.cache_clear()


@pytest.fixture
def make_token():
    """Return a factory that builds signed ES256 test JWTs."""
    def _factory(**overrides) -> str:
        now = int(time.time())
        key = overrides.pop("signing_key", _TEST_EC_PRIVATE_KEY)
        alg = overrides.pop("alg", "ES256")
        kid = overrides.pop("kid", TEST_KID)
        payload = {
            "sub": str(uuid.uuid4()),
            "email": "traveler@travio.app",
            "aud": "authenticated",
            "iss": TEST_ISSUER,
            "exp": now + 3600,
            "iat": now,
        }
        payload.update(overrides)
        headers = {"kid": kid} if kid is not None else {}
        return jwt.encode(payload, key, algorithm=alg, headers=headers)

    return _factory


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated in-memory SQLite session per test."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        try:
            yield session
        finally:
            await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[httpx.AsyncClient, None]:
    """Provide an HTTPX test client with get_db overridden to the test session."""
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as async_client:
            yield async_client
    finally:
        app.dependency_overrides.clear()
