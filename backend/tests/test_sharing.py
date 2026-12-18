import uuid
import pytest

from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember


def _headers(make_token, user_id: uuid.UUID, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(user_id), email=email)}"}


async def _seed_trip(db_session):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="sho@travio.app", display_name="Asha"),
            Profile(id=editor_id, email="she@travio.app", display_name="Ravi"),
            Profile(id=viewer_id, email="shv@travio.app", display_name="Meera"),
            Profile(id=stranger_id, email="shs@travio.app", display_name="Stranger"),
        ]
    )
    await db_session.flush()
    trip = Trip(
        owner_id=owner_id,
        title="Mysuru Shareable",
        destination_name="Mysuru",
        num_days=1,
        travelers=2,
        currency="INR",
        budget={"total_estimate": 10000.0, "per_person": 5000.0, "breakdown": {"stay": 6000.0, "food": 4000.0}},
    )
    db_session.add(trip)
    await db_session.flush()
    day1 = TripDay(trip_id=trip.id, day_number=1, title="Royal Day")
    db_session.add(day1)
    await db_session.flush()
    db_session.add(
        TripItem(
            day_id=day1.id,
            position=1,
            name="Mysuru Palace",
            category="sights",
            lat=12.305,
            lon=76.655,
        )
    )
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    return trip.id, trip.updated_at, owner_id, editor_id, viewer_id, stranger_id


@pytest.mark.parametrize(
    "method,suffix,body",
    [
        ("GET", "/sharing", None),
        ("PUT", "/sharing", {"enabled": True, "show_budget": False}),
        ("POST", "/sharing/reset", None),
    ],
)
async def test_sharing_routes_require_auth(client, method, suffix, body):
    resp = await client.request(method, f"/api/v1/trips/{uuid.uuid4()}{suffix}", json=body)
    assert resp.status_code == 401


async def test_sharing_owner_lifecycle_preserves_updated_at_and_blocks_non_owners(
    client, make_token, db_session
):
    trip_id, orig_updated_at, owner_id, editor_id, viewer_id, stranger_id = await _seed_trip(
        db_session
    )
    owner_h = _headers(make_token, owner_id, "sho@travio.app")
    editor_h = _headers(make_token, editor_id, "she@travio.app")
    viewer_h = _headers(make_token, viewer_id, "shv@travio.app")
    stranger_h = _headers(make_token, stranger_id, "shs@travio.app")

    # Stranger -> 404
    assert (await client.get(f"/api/v1/trips/{trip_id}/sharing", headers=stranger_h)).status_code == 404
    assert (
        await client.put(
            f"/api/v1/trips/{trip_id}/sharing",
            headers=stranger_h,
            json={"enabled": True, "show_budget": False},
        )
    ).status_code == 404
    assert (await client.post(f"/api/v1/trips/{trip_id}/sharing/reset", headers=stranger_h)).status_code == 404

    # Initial status is off
    init_owner = (await client.get(f"/api/v1/trips/{trip_id}/sharing", headers=owner_h)).json()
    assert init_owner["enabled"] is False
    assert init_owner["url_path"] is None
    assert init_owner["show_budget"] is False
    assert init_owner["enabled_at"] is None
    assert init_owner["can_manage"] is True

    # Reset while off -> 409 sharing_off
    reset_off = await client.post(f"/api/v1/trips/{trip_id}/sharing/reset", headers=owner_h)
    assert reset_off.status_code == 409
    assert reset_off.json()["code"] == "sharing_off"

    # Viewer and Editor cannot toggle or reset -> 403
    for h in (viewer_h, editor_h):
        assert (
            await client.put(
                f"/api/v1/trips/{trip_id}/sharing",
                headers=h,
                json={"enabled": True, "show_budget": False},
            )
        ).status_code == 403
        assert (await client.post(f"/api/v1/trips/{trip_id}/sharing/reset", headers=h)).status_code == 403

    # Owner enables sharing
    en_resp = await client.put(
        f"/api/v1/trips/{trip_id}/sharing",
        headers=owner_h,
        json={"enabled": True, "show_budget": False},
    )
    assert en_resp.status_code == 200
    en = en_resp.json()
    assert en["enabled"] is True
    assert en["url_path"].startswith("/share/")
    tok1 = en["url_path"].split("/share/", 1)[1]
    assert len(tok1) == 32
    assert en["show_budget"] is False
    assert en["enabled_at"] is not None
    assert en["can_manage"] is True

    # Viewer can read the active link, with can_manage=False
    v_read = (await client.get(f"/api/v1/trips/{trip_id}/sharing", headers=viewer_h)).json()
    assert v_read["enabled"] is True
    assert v_read["url_path"] == en["url_path"]
    assert v_read["can_manage"] is False

    # Toggling show_budget does NOT change the active token
    bud_resp = await client.put(
        f"/api/v1/trips/{trip_id}/sharing",
        headers=owner_h,
        json={"enabled": True, "show_budget": True},
    )
    assert bud_resp.status_code == 200
    assert bud_resp.json()["url_path"] == en["url_path"]
    assert bud_resp.json()["show_budget"] is True

    # Reset mints a new token; old token immediately fails, new token succeeds
    res_resp = await client.post(f"/api/v1/trips/{trip_id}/sharing/reset", headers=owner_h)
    assert res_resp.status_code == 200
    tok2 = res_resp.json()["url_path"].split("/share/", 1)[1]
    assert tok2 != tok1
    assert (await client.get(f"/api/v1/share/{tok1}")).status_code == 404
    assert (await client.get(f"/api/v1/share/{tok2}")).status_code == 200

    # Disabling clears token + enabled_at and stops public access immediately
    dis_resp = await client.put(
        f"/api/v1/trips/{trip_id}/sharing",
        headers=owner_h,
        json={"enabled": False, "show_budget": True},
    )
    assert dis_resp.status_code == 200
    assert dis_resp.json()["enabled"] is False
    assert dis_resp.json()["url_path"] is None
    assert (await client.get(f"/api/v1/share/{tok2}")).status_code == 404

    # None of the sharing operations modified trips.updated_at
    fresh_trip = await db_session.get(Trip, trip_id)
    await db_session.refresh(fresh_trip)
    assert fresh_trip.updated_at == orig_updated_at
