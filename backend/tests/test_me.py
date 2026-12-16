import uuid
import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile


async def test_first_get_me_creates_profile(client: httpx.AsyncClient, make_token):
    user_id = str(uuid.uuid4())
    token = make_token(
        sub=user_id,
        email="first@travio.app",
        user_metadata={"full_name": "Nandan Naik"},
    )

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == user_id
    assert data["email"] == "first@travio.app"
    assert data["display_name"] == "Nandan Naik"
    assert data["currency"] == "INR"


async def test_second_get_me_reuses_profile_without_duplicate(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    make_token,
):
    user_id = str(uuid.uuid4())
    token = make_token(sub=user_id, email="repeat@travio.app")

    first = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    second = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]

    count_result = await db_session.execute(
        select(func.count()).select_from(Profile).where(Profile.id == uuid.UUID(user_id))
    )
    assert count_result.scalar_one() == 1


async def test_patch_me_updates_allowed_fields(client: httpx.AsyncClient, make_token):
    token = make_token(email="patcher@travio.app")

    response = await client.patch(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "display_name": "  Meera Rao  ",
            "home_city": "Mumbai",
            "currency": "USD",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["display_name"] == "Meera Rao"
    assert data["home_city"] == "Mumbai"
    assert data["currency"] == "USD"


async def test_patch_me_rejects_invalid_currency(client: httpx.AsyncClient, make_token):
    token = make_token(email="currency@travio.app")

    lower_res = await client.patch(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"currency": "inr"},
    )
    long_res = await client.patch(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"currency": "RUPEE"},
    )

    assert lower_res.status_code == 422
    assert long_res.status_code == 422


async def test_patch_me_rejects_extra_fields_like_email(
    client: httpx.AsyncClient,
    make_token,
):
    token = make_token(email="locked@travio.app")

    response = await client.patch(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"email": "x@y.com"},
    )

    assert response.status_code == 422


async def test_user_a_cannot_access_user_b_profile(
    client: httpx.AsyncClient,
    make_token,
):
    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())
    token_a = make_token(sub=user_a, email="usera@travio.app")
    token_b = make_token(sub=user_b, email="userb@travio.app")

    await client.patch(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token_b}"},
        json={"display_name": "Secret User B"},
    )

    response_a = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token_a}"},
    )

    assert response_a.status_code == 200
    data_a = response_a.json()
    assert data_a["id"] == user_a
    assert data_a["email"] == "usera@travio.app"
    assert data_a["display_name"] != "Secret User B"
