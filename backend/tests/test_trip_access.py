from fastapi import HTTPException
import pytest
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.trip import Trip, TripMember
from app.services.trips.access import get_trip_for


async def _seed_trip_with_members(db_session: AsyncSession):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()

    db_session.add_all(
        [
            Profile(id=owner_id, email="owner@travio.app"),
            Profile(id=editor_id, email="editor@travio.app"),
            Profile(id=viewer_id, email="viewer@travio.app"),
            Profile(id=stranger_id, email="stranger@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(owner_id=owner_id, title="Shared Goa Trip", num_days=2, travelers=2)
    db_session.add(trip)
    await db_session.flush()

    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    return trip.id, owner_id, editor_id, viewer_id, stranger_id


async def test_role_based_trip_access(client, make_token, db_session):
    trip_id, owner_id, editor_id, viewer_id, stranger_id = await _seed_trip_with_members(
        db_session
    )

    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='owner@travio.app')}"}
    editor_h = {"Authorization": f"Bearer {make_token(sub=str(editor_id), email='editor@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='stranger@travio.app')}"}

    # All 3 members can view; stranger gets 404
    for h, expected_role in [(owner_h, "OWNER"), (editor_h, "EDITOR"), (viewer_h, "VIEWER")]:
        resp = await client.get(f"/api/v1/trips/{trip_id}", headers=h)
        assert resp.status_code == 200
        assert resp.json()["my_role"] == expected_role

    assert (await client.get(f"/api/v1/trips/{trip_id}", headers=stranger_h)).status_code == 404

    # VIEWER cannot PATCH; stranger gets 404; EDITOR can PATCH
    viewer_patch = await client.patch(
        f"/api/v1/trips/{trip_id}", headers=viewer_h, json={"title": "Hacked"}
    )
    assert viewer_patch.status_code == 403
    assert viewer_patch.json()["detail"] == "You don't have permission to change this trip."

    stranger_patch = await client.patch(
        f"/api/v1/trips/{trip_id}", headers=stranger_h, json={"title": "Hacked"}
    )
    assert stranger_patch.status_code == 404

    editor_patch = await client.patch(
        f"/api/v1/trips/{trip_id}", headers=editor_h, json={"title": "Updated Title"}
    )
    assert editor_patch.status_code == 200
    assert editor_patch.json()["title"] == "Updated Title"

    # Only OWNER can DELETE (EDITOR & VIEWER get 403; stranger gets 404)
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=viewer_h)).status_code == 403
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=editor_h)).status_code == 403
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=stranger_h)).status_code == 404
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=owner_h)).status_code == 204


async def test_get_trip_for_dependency_enforces_roles(db_session):
    trip_id, owner_id, editor_id, viewer_id, stranger_id = await _seed_trip_with_members(
        db_session
    )

    with pytest.raises(HTTPException) as exc_info:
        await get_trip_for(db_session, stranger_id, trip_id, need="view")
    assert exc_info.value.status_code == 404

    with pytest.raises(HTTPException) as exc_info:
        await get_trip_for(db_session, viewer_id, trip_id, need="edit")
    assert exc_info.value.status_code == 403

    with pytest.raises(HTTPException) as exc_info:
        await get_trip_for(db_session, editor_id, trip_id, need="owner")
    assert exc_info.value.status_code == 403

    trip, role = await get_trip_for(db_session, editor_id, trip_id, need="edit", load_details=True)
    assert trip.id == trip_id
    assert role == "EDITOR"

    owner_trip, owner_role = await get_trip_for(db_session, owner_id, trip_id, need="owner")
    assert owner_trip.id == trip_id
    assert owner_role == "OWNER"
