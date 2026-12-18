from datetime import date, datetime, timedelta, timezone
import uuid
import httpx
import pytest

from app.api.deps import (
    _flight_search_cache,
    _flight_search_limiter,
    get_duffel_client,
)
from app.core.config import get_settings
from app.main import app
from app.models.profile import Profile
from app.models.trip import Trip, TripMember
from app.services.duffel import DuffelClient

TEST_DUFFEL_KEY = "duffel_test_trip_token_54321"


@pytest.fixture(autouse=True)
async def reset_flight_test_state(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DUFFEL_API_KEY", TEST_DUFFEL_KEY)
    monkeypatch.setenv("DUFFEL_ALLOW_LIVE", "false")
    monkeypatch.setenv("FLIGHT_SEARCH_RATE_LIMIT_PER_MINUTE", "15")
    get_settings.cache_clear()
    await _flight_search_cache.clear()
    await _flight_search_limiter.clear()
    yield
    await _flight_search_cache.clear()
    await _flight_search_limiter.clear()
    app.dependency_overrides.pop(get_duffel_client, None)
    get_settings.cache_clear()


def _raw_offer(
    offer_id: str,
    *,
    amount: str = "4850.00",
    expires_at: datetime | None = None,
    dep_at: str = "2026-12-20T09:15:00Z",
) -> dict:
    exp = expires_at or (datetime.now(timezone.utc) + timedelta(minutes=20))
    return {
        "id": offer_id,
        "live_mode": False,
        "total_amount": amount,
        "total_currency": "INR",
        "expires_at": exp.isoformat(),
        "owner": {"id": "arl_6e", "name": "IndiGo", "iata_code": "6E"},
        "conditions": {
            "refund_before_departure": {"allowed": False},
            "change_before_departure": {"allowed": True},
        },
        "slices": [
            {
                "origin": {"iata_code": "BLR"},
                "destination": {"iata_code": "GOI"},
                "duration": "PT1H15M",
                "segments": [
                    {
                        "departing_at": dep_at,
                        "arriving_at": "2026-12-20T10:30:00Z",
                        "origin": {"iata_code": "BLR"},
                        "destination": {"iata_code": "GOI"},
                        "marketing_carrier": {"name": "IndiGo", "iata_code": "6E"},
                        "operating_carrier": {"name": "IndiGo", "iata_code": "6E"},
                        "marketing_carrier_flight_number": "512",
                    }
                ],
            }
        ],
    }


def _install_fake_duffel(handler):
    http = httpx.AsyncClient(base_url="https://api.duffel.com", transport=httpx.MockTransport(handler))
    app.dependency_overrides[get_duffel_client] = lambda: DuffelClient(
        http_client=http,
        settings=get_settings(),
        search_cache=_flight_search_cache,
    )
    return http


async def _seed_trip(db_session):
    owner_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="fl-owner@travio.app"),
            Profile(id=viewer_id, email="fl-viewer@travio.app"),
            Profile(id=stranger_id, email="fl-stranger@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(
        owner_id=owner_id,
        title="Goa Break",
        destination_name="Goa",
        start_date=date(2026, 12, 20),
        num_days=3,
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


async def test_flight_search_save_refresh_expiry_duplicate_and_delete(
    client, make_token, db_session
):
    trip_id, owner_id, viewer_id, stranger_id = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='fl-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='fl-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='fl-stranger@travio.app')}"}

    current_state = {"mode": "live"}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/air/offer_requests":
            return httpx.Response(
                200,
                json={"data": {"offers": [_raw_offer("off_saved", amount="5100.00"), _raw_offer("off_old", expires_at=datetime.now(timezone.utc) - timedelta(minutes=5))]}},
            )
        if request.method == "GET" and request.url.path == "/air/offers/off_saved":
            if current_state["mode"] == "gone":
                return httpx.Response(410, json={"errors": [{"title": "Gone"}]})
            return httpx.Response(200, json={"data": _raw_offer("off_saved", amount="4950.00")})
        if request.method == "GET" and request.url.path == "/air/offers/off_old":
            return httpx.Response(
                200,
                json={"data": _raw_offer("off_old", expires_at=datetime.now(timezone.utc) - timedelta(minutes=5))},
            )
        return httpx.Response(404)

    http = _install_fake_duffel(handler)
    async with http:
        # Viewer gets 403, stranger gets 404, owner/editor can search
        viewer_search = await client.post(
            f"/api/v1/trips/{trip_id}/flights/search",
            headers=viewer_h,
            json={
                "origin": "BLR",
                "destination": "GOI",
                "departure_date": "2026-12-20",
                "adults": 1,
                "cabin_class": "economy",
            },
        )
        assert viewer_search.status_code == 403

        search_resp = await client.post(
            f"/api/v1/trips/{trip_id}/flights/search",
            headers=owner_h,
            json={
                "origin": "BLR",
                "destination": "GOI",
                "departure_date": "2026-12-20",
                "adults": 1,
                "cabin_class": "economy",
            },
        )
        assert search_resp.status_code == 200
        assert search_resp.json()["test_mode"] is True
        assert [o["offer_id"] for o in search_resp.json()["offers"]] == ["off_old", "off_saved"]

        assert (
            await client.post(
                f"/api/v1/trips/{trip_id}/flights/search",
                headers=stranger_h,
                json={"origin": "BLR", "destination": "GOI", "departure_date": "2026-12-20"},
            )
        ).status_code == 404

        # Viewer cannot save -> 403
        assert (
            await client.post(
                f"/api/v1/trips/{trip_id}/flights",
                headers=viewer_h,
                json={"offer_id": "off_saved"},
            )
        ).status_code == 403

        # Saving an expired offer -> 409 offer_expired
        exp_save = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={"offer_id": "off_old"},
        )
        assert exp_save.status_code == 409
        assert exp_save.json()["code"] == "offer_expired"

        # Save live offer -> server re-fetches 4950.00 price
        saved = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={"offer_id": "off_saved"},
        )
        assert saved.status_code == 201
        saved_json = saved.json()
        assert saved_json["total_amount"] == "4950.00"
        assert saved_json["expired"] is False
        flight_id = saved_json["id"]

        # Duplicate save -> 409 duplicate_offer
        dup = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={"offer_id": "off_saved"},
        )
        assert dup.status_code == 409
        assert dup.json()["code"] == "duplicate_offer"

        # Refresh when gone -> marks available=False, expired=True
        current_state["mode"] = "gone"
        refreshed = await client.post(
            f"/api/v1/trips/{trip_id}/flights/{flight_id}/refresh",
            headers=owner_h,
        )
        assert refreshed.status_code == 200
        assert refreshed.json()["available"] is False
        assert refreshed.json()["expired"] is True

        # Delete saved flight
        assert (
            await client.delete(
                f"/api/v1/trips/{trip_id}/flights/{flight_id}",
                headers=viewer_h,
            )
        ).status_code == 403
        assert (
            await client.delete(
                f"/api/v1/trips/{trip_id}/flights/{flight_id}",
                headers=owner_h,
            )
        ).status_code == 204


async def test_live_token_and_missing_key_return_503_safely(
    client, make_token, db_session, monkeypatch: pytest.MonkeyPatch
):
    trip_id, owner_id, *_ = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='fl-owner@travio.app')}"}

    live_secret = "duffel_live_super_secret_should_never_leak"
    monkeypatch.setenv("DUFFEL_API_KEY", live_secret)
    monkeypatch.setenv("DUFFEL_ALLOW_LIVE", "false")
    get_settings.cache_clear()

    resp = await client.post(
        f"/api/v1/trips/{trip_id}/flights/search",
        headers=owner_h,
        json={"origin": "BLR", "destination": "GOI", "departure_date": "2026-12-20"},
    )
    assert resp.status_code == 503
    assert live_secret not in resp.text

    monkeypatch.setenv("DUFFEL_API_KEY", "")
    get_settings.cache_clear()
    resp2 = await client.post(
        f"/api/v1/trips/{trip_id}/flights/search",
        headers=owner_h,
        json={"origin": "BLR", "destination": "GOI", "departure_date": "2026-12-20"},
    )
    assert resp2.status_code == 503
    travel_resp = await client.get(f"/api/v1/trips/{trip_id}/travel", headers=owner_h)
    assert travel_resp.status_code == 200
    assert travel_resp.json()["duffel_configured"] is False


async def test_save_flight_ignores_client_price_and_uses_server_offer(
    client, make_token, db_session
):
    trip_id, owner_id, *_ = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='fl-owner@travio.app')}"}

    server_offer = _raw_offer("off_server_truth", amount="6120.00")
    server_offer["total_currency"] = "USD"
    http = _install_fake_duffel(
        lambda _req: httpx.Response(200, json={"data": server_offer})
    )
    async with http:
        saved = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={
                "offer_id": "off_server_truth",
                "total_amount": "1.00",
                "total_currency": "INR",
            },
        )
        assert saved.status_code == 201
        body = saved.json()
        assert body["total_amount"] == "6120.00"
        assert body["total_currency"] == "USD"


async def test_non_test_duffel_token_blocks_search_save_refresh_without_calling_http(
    client, make_token, db_session, monkeypatch: pytest.MonkeyPatch
):
    trip_id, owner_id, *_ = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='fl-owner@travio.app')}"}

    transport_calls: list[httpx.Request] = []

    def tracking_handler(req: httpx.Request) -> httpx.Response:
        transport_calls.append(req)
        return httpx.Response(200, json={"data": _raw_offer("off_ok")})

    # Seed one saved flight under a test key first
    fake_http = _install_fake_duffel(tracking_handler)
    async with fake_http:
        saved = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={"offer_id": "off_ok"},
        )
        assert saved.status_code == 201
        flight_id = saved.json()["id"]

    # Swap out override and wire a tracking AsyncClient into app.state under a live key
    app.dependency_overrides.pop(get_duffel_client, None)
    transport_calls.clear()
    live_token = "duffel_live_x"
    monkeypatch.setenv("DUFFEL_API_KEY", live_token)
    monkeypatch.setenv("DUFFEL_ALLOW_LIVE", "false")
    get_settings.cache_clear()

    prev_http = getattr(app.state, "duffel_http_client", None)
    app.state.duffel_http_client = httpx.AsyncClient(
        base_url="https://api.duffel.com",
        transport=httpx.MockTransport(tracking_handler),
    )
    try:
        r_search = await client.post(
            f"/api/v1/trips/{trip_id}/flights/search",
            headers=owner_h,
            json={"origin": "BLR", "destination": "GOI", "departure_date": "2026-12-20"},
        )
        r_save = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={"offer_id": "off_another"},
        )
        r_refresh = await client.post(
            f"/api/v1/trips/{trip_id}/flights/{flight_id}/refresh",
            headers=owner_h,
        )
        for resp in (r_search, r_save, r_refresh):
            assert resp.status_code == 503
            assert live_token not in resp.text
        assert transport_calls == []
    finally:
        await app.state.duffel_http_client.aclose()
        if prev_http is not None:
            app.state.duffel_http_client = prev_http
        else:
            delattr(app.state, "duffel_http_client")


@pytest.mark.parametrize(
    "endpoint_key",
    ["save_flight", "refresh_flight", "delete_flight", "add_stay", "patch_stay", "delete_stay"],
)
async def test_viewer_403_and_stranger_404_on_flights_and_stays_writes(
    client, make_token, db_session, endpoint_key
):
    trip_id, owner_id, viewer_id, stranger_id = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='fl-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='fl-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='fl-stranger@travio.app')}"}

    http = _install_fake_duffel(
        lambda _req: httpx.Response(200, json={"data": _raw_offer("off_perm_1")})
    )
    async with http:
        flight_id = (
            await client.post(
                f"/api/v1/trips/{trip_id}/flights",
                headers=owner_h,
                json={"offer_id": "off_perm_1"},
            )
        ).json()["id"]
        stay_id = (
            await client.post(
                f"/api/v1/trips/{trip_id}/stays",
                headers=owner_h,
                json={"name": "Stay 1", "check_in": "2026-12-20", "check_out": "2026-12-22"},
            )
        ).json()["id"]

        requests_map = {
            "save_flight": ("POST", f"/api/v1/trips/{trip_id}/flights", {"offer_id": "off_perm_2"}),
            "refresh_flight": ("POST", f"/api/v1/trips/{trip_id}/flights/{flight_id}/refresh", None),
            "delete_flight": ("DELETE", f"/api/v1/trips/{trip_id}/flights/{flight_id}", None),
            "add_stay": (
                "POST",
                f"/api/v1/trips/{trip_id}/stays",
                {"name": "X", "check_in": "2026-12-20", "check_out": "2026-12-21"},
            ),
            "patch_stay": ("PATCH", f"/api/v1/trips/{trip_id}/stays/{stay_id}", {"notes": "Hi"}),
            "delete_stay": ("DELETE", f"/api/v1/trips/{trip_id}/stays/{stay_id}", None),
        }
        method, url, payload = requests_map[endpoint_key]
        assert (await client.request(method, url, headers=viewer_h, json=payload)).status_code == 403
        assert (await client.request(method, url, headers=stranger_h, json=payload)).status_code == 404


async def test_flight_writes_advance_trip_updated_at(client, make_token, db_session):
    trip_id, owner_id, *_ = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='fl-owner@travio.app')}"}

    t0 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    http = _install_fake_duffel(
        lambda _req: httpx.Response(200, json={"data": _raw_offer("off_ts_1")})
    )
    async with http:
        saved = await client.post(
            f"/api/v1/trips/{trip_id}/flights",
            headers=owner_h,
            json={"offer_id": "off_ts_1"},
        )
        assert saved.status_code == 201
        flight_id = saved.json()["id"]
        t1 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
        assert t1 != t0

        refreshed = await client.post(
            f"/api/v1/trips/{trip_id}/flights/{flight_id}/refresh",
            headers=owner_h,
        )
        assert refreshed.status_code == 200
        t2 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
        assert t2 != t1

        deleted = await client.delete(
            f"/api/v1/trips/{trip_id}/flights/{flight_id}",
            headers=owner_h,
        )
        assert deleted.status_code == 204
        t3 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
        assert t3 != t2
