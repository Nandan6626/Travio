from datetime import date
import uuid

from app.models.profile import Profile
from app.models.trip import Trip, TripMember


async def _seed_trip(db_session):
    owner_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="st-owner@travio.app"),
            Profile(id=viewer_id, email="st-viewer@travio.app"),
            Profile(id=stranger_id, email="st-stranger@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(
        owner_id=owner_id,
        title="Goa Stays",
        destination_name="Goa",
        start_date=date(2026, 12, 20),
        num_days=4,
        travelers=2,
    )
    db_session.add(trip)
    await db_session.flush()
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    return trip.id, owner_id, viewer_id, stranger_id


async def test_stays_crud_date_validation_warnings_and_permissions(client, make_token, db_session):
    trip_id, owner_id, viewer_id, stranger_id = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='st-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='st-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='st-stranger@travio.app')}"}

    # Invalid dates: check_out <= check_in -> 422
    bad = await client.post(
        f"/api/v1/trips/{trip_id}/stays",
        headers=owner_h,
        json={"name": "Bad Hotel", "check_in": "2026-12-22", "check_out": "2026-12-22"},
    )
    assert bad.status_code == 422

    # Viewer -> 403, stranger -> 404
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/stays",
            headers=viewer_h,
            json={"name": "X", "check_in": "2026-12-20", "check_out": "2026-12-22"},
        )
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/trips/{trip_id}/travel", headers=stranger_h)
    ).status_code == 404

    # Create stay extending past trip end_date (2026-12-23) -> triggers date warning
    t0 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    created = await client.post(
        f"/api/v1/trips/{trip_id}/stays",
        headers=owner_h,
        json={
            "name": "Taj Fort Aguada",
            "address": "Sinquerim, Goa",
            "check_in": "2026-12-20",
            "check_out": "2026-12-24",
            "price_total": 36000,
            "currency": "INR",
            "notes": "Sea view room",
        },
    )
    assert created.status_code == 201
    stay = created.json()
    assert stay["nights"] == 4
    stay_id = stay["id"]
    t1 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    assert t1 != t0

    travel = await client.get(f"/api/v1/trips/{trip_id}/travel", headers=viewer_h)
    assert travel.status_code == 200
    assert len(travel.json()["stays"]) == 1
    assert any("Taj Fort Aguada" in w for w in travel.json()["warnings"])

    # Patch stay back inside trip dates -> warning clears
    patched = await client.patch(
        f"/api/v1/trips/{trip_id}/stays/{stay_id}",
        headers=owner_h,
        json={"check_out": "2026-12-23", "notes": "Early check-in requested"},
    )
    assert patched.status_code == 200
    assert patched.json()["nights"] == 3
    t2 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    assert t2 != t1

    travel2 = await client.get(f"/api/v1/trips/{trip_id}/travel", headers=owner_h)
    assert travel2.json()["warnings"] == []

    # Delete stay
    assert (
        await client.delete(f"/api/v1/trips/{trip_id}/stays/{stay_id}", headers=viewer_h)
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/trips/{trip_id}/stays/{stay_id}", headers=owner_h)
    ).status_code == 204
    t3 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    assert t3 != t2
