import uuid
import httpx
import pytest
from httpx import ASGITransport
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import app.models  # noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.profile import Profile


async def test_create_profile_defaults_and_timestamps(db_session: AsyncSession):
    profile_id = uuid.uuid4()
    profile = Profile(
        id=profile_id,
        email="traveler@travio.app",
        display_name="Asha",
        home_city="Bengaluru",
    )
    db_session.add(profile)
    await db_session.commit()

    result = await db_session.execute(
        select(Profile).where(Profile.id == profile_id)
    )
    saved = result.scalar_one()

    assert saved.email == "traveler@travio.app"
    assert saved.currency == "INR"
    assert saved.created_at is not None
    assert saved.updated_at is not None


async def test_duplicate_profile_email_raises_integrity_error(db_session: AsyncSession):
    first = Profile(id=uuid.uuid4(), email="dup@travio.app")
    second = Profile(id=uuid.uuid4(), email="dup@travio.app")

    db_session.add(first)
    await db_session.commit()

    db_session.add(second)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_health_db_ok(client: httpx.AsyncClient):
    response = await client.get("/api/v1/health/db")

    assert response.status_code == 200
    assert response.json() == {"database": "ok"}


async def test_health_db_unavailable_hides_connection_details():
    class FailingSession:
        async def execute(self, *_args, **_kwargs):
            raise RuntimeError(
                "Connection failed to sqlite+aiosqlite:///secret or postgres://user:pass@host/db"
            )

    async def override_failing_db():
        yield FailingSession()

    app.dependency_overrides[get_db] = override_failing_db
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as async_client:
            response = await async_client.get("/api/v1/health/db")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"database": "unavailable"}
    body_lower = response.text.lower()
    assert "sqlite" not in body_lower
    assert "postgres" not in body_lower


def test_base_metadata_registers_profiles_table():
    assert "profiles" in Base.metadata.tables
