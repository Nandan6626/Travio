import uuid
import httpx
import pytest

from app.api.deps import get_osrm_client
from app.core.config import Settings
from app.main import app
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.services.cache import TTLCache
from app.services.osrm import OsrmClient


@pytest.fixture
def mock_osrm():
    transport = httpx.MockTransport(lambda _req: httpx.Response(503))
    http = httpx.AsyncClient(transport=transport)
    osrm = OsrmClient(http, Settings(), cache=TTLCache(maxsize=50, ttl=60), min_interval_seconds=0.0)
    app.dependency_overrides[get_osrm_client] = lambda: osrm
    yield osrm
    app.dependency_overrides.pop(get_osrm_client, None)


async def test_reorder_within_day_move_between_days_and_validation(
    client, make_token, db_session, mock_osrm
):
    owner_id = uuid.uuid4()
    db_session.add(Profile(id=owner_id, email="ord@travio.app"))
    await db_session.flush()

    trip = Trip(owner_id=owner_id, title="Order Trip", num_days=2, travelers=2)
    db_session.add(trip)
    await db_session.flush()
    db_session.add(TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"))

    d1 = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    d2 = TripDay(trip_id=trip.id, day_number=2, title="Day 2")
    db_session.add_all([d1, d2])
    await db_session.flush()

    s1 = TripItem(day_id=d1.id, position=1, name="A", category="sights", lat=15.30, lon=73.80)
    s2 = TripItem(day_id=d1.id, position=2, name="B", category="food", lat=15.32, lon=73.82)
    s3 = TripItem(day_id=d1.id, position=3, name="C", category="nature", lat=15.34, lon=73.84)
    s4 = TripItem(day_id=d2.id, position=1, name="D", category="temples", lat=15.40, lon=73.90)
    db_session.add_all([s1, s2, s3, s4])
    await db_session.commit()

    headers = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='ord@travio.app')}"}
    detail = (await client.get(f"/api/v1/trips/{trip.id}", headers=headers)).json()
    ver = detail["updated_at"]

    # Validation checks: missing item, duplicate, unknown id -> 422
    assert (
        await client.put(
            f"/api/v1/trips/{trip.id}/days/{d1.id}/order",
            headers=headers,
            json={"base_updated_at": ver, "item_ids": [str(s1.id), str(s2.id)]},
        )
    ).status_code == 422
    assert (
        await client.put(
            f"/api/v1/trips/{trip.id}/days/{d1.id}/order",
            headers=headers,
            json={"base_updated_at": ver, "item_ids": [str(s1.id), str(s1.id), str(s2.id), str(s3.id)]},
        )
    ).status_code == 422
    assert (
        await client.put(
            f"/api/v1/trips/{trip.id}/days/{d1.id}/order",
            headers=headers,
            json={"base_updated_at": ver, "item_ids": [str(s1.id), str(s2.id), str(s3.id), str(uuid.uuid4())]},
        )
    ).status_code == 422

    # Item from another trip -> 422 and no data changed
    other_trip = Trip(owner_id=owner_id, title="Foreign Trip", num_days=1, travelers=2)
    db_session.add(other_trip)
    await db_session.flush()
    other_day = TripDay(trip_id=other_trip.id, day_number=1, title="Other Day")
    db_session.add(other_day)
    await db_session.flush()
    foreign_item = TripItem(day_id=other_day.id, position=1, name="Foreign Stop", category="sights", lat=15.5, lon=73.9)
    db_session.add(foreign_item)
    await db_session.commit()

    assert (
        await client.put(
            f"/api/v1/trips/{trip.id}/days/{d1.id}/order",
            headers=headers,
            json={"base_updated_at": ver, "item_ids": [str(s1.id), str(s2.id), str(s3.id), str(foreign_item.id)]},
        )
    ).status_code == 422
    unchanged = (await client.get(f"/api/v1/trips/{trip.id}", headers=headers)).json()
    assert [(i["position"], i["name"]) for i in unchanged["days"][0]["items"]] == [
        (1, "A"),
        (2, "B"),
        (3, "C"),
    ]

    # 1. Reorder within day 1: [C, A, B] -> survives a fresh GET
    reord = await client.put(
        f"/api/v1/trips/{trip.id}/days/{d1.id}/order",
        headers=headers,
        json={"base_updated_at": ver, "item_ids": [str(s3.id), str(s1.id), str(s2.id)]},
    )
    assert reord.status_code == 200
    ver = reord.json()["updated_at"]

    fresh = (await client.get(f"/api/v1/trips/{trip.id}", headers=headers)).json()
    assert [(i["position"], i["name"]) for i in fresh["days"][0]["items"]] == [
        (1, "C"),
        (2, "A"),
        (3, "B"),
    ]

    # 2. Move A from day 1 into day 2 at top: [A, D] -> both days renumbered 1..n cleanly
    move_resp = await client.put(
        f"/api/v1/trips/{trip.id}/days/{d2.id}/order",
        headers=headers,
        json={"base_updated_at": ver, "item_ids": [str(s1.id), str(s4.id)]},
    )
    assert move_resp.status_code == 200

    persisted = (await client.get(f"/api/v1/trips/{trip.id}", headers=headers)).json()
    assert [(i["position"], i["name"]) for i in persisted["days"][0]["items"]] == [
        (1, "C"),
        (2, "B"),
    ]
    assert [(i["position"], i["name"]) for i in persisted["days"][1]["items"]] == [
        (1, "A"),
        (2, "D"),
    ]
