import uuid
import httpx

from app.api.deps import get_osrm_client
from app.core.config import Settings
from app.main import app
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.services.cache import TTLCache
from app.services.osrm import OsrmClient


async def test_recompute_day_uses_osrm_legs_and_falls_back_on_error_and_single_stop(
    client, make_token, db_session
):
    owner_id = uuid.uuid4()
    db_session.add(Profile(id=owner_id, email="route@travio.app"))
    await db_session.flush()

    trip = Trip(owner_id=owner_id, title="Route Trip", num_days=1, travelers=2)
    db_session.add(trip)
    await db_session.flush()
    db_session.add(TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"))

    day = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    db_session.add(day)
    await db_session.flush()

    s1 = TripItem(day_id=day.id, position=1, name="A", category="sights", lat=15.30, lon=73.80)
    s2 = TripItem(day_id=day.id, position=2, name="B", category="food", lat=15.35, lon=73.85)
    db_session.add_all([s1, s2])
    await db_session.commit()

    headers = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='route@travio.app')}"}
    ver = (await client.get(f"/api/v1/trips/{trip.id}", headers=headers)).json()["updated_at"]

    # 1. Mock OSRM success -> route source "osrm" and travel_from_prev_min from leg
    def ok_handler(_req):
        return httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "distance": 8400.0,
                        "duration": 1080.0,
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[73.85, 15.35], [73.82, 15.32], [73.80, 15.30]],
                        },
                        "legs": [{"duration": 1080.0}],
                    }
                ],
            },
        )

    ok_osrm = OsrmClient(
        httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)),
        Settings(),
        cache=TTLCache(maxsize=20, ttl=60),
        min_interval_seconds=0.0,
    )
    app.dependency_overrides[get_osrm_client] = lambda: ok_osrm
    try:
        reord = await client.put(
            f"/api/v1/trips/{trip.id}/days/{day.id}/order",
            headers=headers,
            json={"base_updated_at": ver, "item_ids": [str(s2.id), str(s1.id)]},
        )
    finally:
        app.dependency_overrides.pop(get_osrm_client, None)

    assert reord.status_code == 200
    body1 = reord.json()
    assert body1["days"][0]["route"]["source"] == "osrm"
    assert body1["days"][0]["route"]["distance_km"] == 8.4
    assert body1["days"][0]["items"][0]["travel_from_prev_min"] is None
    assert body1["days"][0]["items"][1]["travel_from_prev_min"] == 18
    ver = body1["updated_at"]

    # 2. OSRM failure -> fallback estimate route + haversine minutes
    fail_osrm = OsrmClient(
        httpx.AsyncClient(transport=httpx.MockTransport(lambda _r: httpx.Response(503))),
        Settings(),
        cache=TTLCache(maxsize=20, ttl=60),
        min_interval_seconds=0.0,
    )
    app.dependency_overrides[get_osrm_client] = lambda: fail_osrm
    try:
        reord2 = await client.put(
            f"/api/v1/trips/{trip.id}/days/{day.id}/order",
            headers=headers,
            json={"base_updated_at": ver, "item_ids": [str(s1.id), str(s2.id)]},
        )
        assert reord2.status_code == 200
        body2 = reord2.json()
        assert body2["days"][0]["route"]["source"] == "estimate"
        assert body2["days"][0]["items"][1]["travel_from_prev_min"] >= 5
        ver = body2["updated_at"]

        # 3. Delete one stop -> 1-stop day has route None and first travel_from_prev_min None
        del_resp = await client.delete(
            f"/api/v1/trips/{trip.id}/items/{s2.id}?base_updated_at={ver}",
            headers=headers,
        )
        assert del_resp.status_code == 200
        body3 = del_resp.json()
        assert body3["days"][0]["route"] is None
        assert body3["days"][0]["items"][0]["travel_from_prev_min"] is None
    finally:
        app.dependency_overrides.pop(get_osrm_client, None)
