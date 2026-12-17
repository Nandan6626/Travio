from datetime import date, datetime, timedelta, timezone
import httpx
import pytest

from app.core.config import Settings
from app.services.cache import TTLCache
from app.services.duffel import (
    DuffelBadRequest,
    DuffelClient,
    DuffelLiveTokenRefused,
    DuffelNotConfigured,
    DuffelOfferGone,
    DuffelUnavailable,
)

TEST_DUFFEL_KEY = "duffel_test_secret_token_98765"
LIVE_DUFFEL_KEY = "duffel_live_forbidden_token_11111"


def _sample_raw_offer(
    offer_id: str = "off_0001",
    *,
    amount: str = "5240.00",
    currency: str = "INR",
    expires_at: str | None = None,
) -> dict:
    exp = expires_at or (datetime.now(timezone.utc) + timedelta(minutes=25)).isoformat()
    return {
        "id": offer_id,
        "live_mode": False,
        "total_amount": amount,
        "total_currency": currency,
        "expires_at": exp,
        "owner": {"id": "arl_ind", "name": "IndiGo", "iata_code": "6E"},
        "passengers": [{"id": "pas_123", "type": "adult", "given_name": "ShouldBeStripped"}],
        "conditions": {
            "refund_before_departure": {"allowed": False},
            "change_before_departure": {"allowed": True},
        },
        "slices": [
            {
                "origin": {"iata_code": "BLR"},
                "destination": {"iata_code": "GOI"},
                "duration": "PT1H20M",
                "segments": [
                    {
                        "departing_at": "2026-12-20T06:30:00Z",
                        "arriving_at": "2026-12-20T07:50:00Z",
                        "origin": {"iata_code": "BLR"},
                        "destination": {"iata_code": "GOI"},
                        "marketing_carrier": {"name": "IndiGo", "iata_code": "6E"},
                        "operating_carrier": {"name": "IndiGo", "iata_code": "6E"},
                        "marketing_carrier_flight_number": "204",
                    }
                ],
            }
        ],
    }


def _client_with_handler(handler, *, settings: Settings | None = None, cache: TTLCache | None = None):
    transport = httpx.MockTransport(handler)
    http = httpx.AsyncClient(base_url="https://api.duffel.com", transport=transport)
    cfg = settings or Settings(duffel_api_key=TEST_DUFFEL_KEY)
    return DuffelClient(http, cfg, search_cache=cache or TTLCache(maxsize=50, ttl=600)), http


def test_refuses_live_key_when_allow_live_false():
    http = httpx.AsyncClient(base_url="https://api.duffel.com")
    with pytest.raises(DuffelLiveTokenRefused):
        DuffelClient(
            http,
            Settings(duffel_api_key=LIVE_DUFFEL_KEY, duffel_allow_live=False),
            search_cache=TTLCache(maxsize=10, ttl=60),
        )


async def test_missing_key_raises_not_configured():
    duffel, http = _client_with_handler(
        lambda _r: httpx.Response(200),
        settings=Settings(duffel_api_key=""),
    )
    async with http:
        with pytest.raises(DuffelNotConfigured):
            await duffel.search_offers("BLR", "GOI", date(2026, 12, 20))


async def test_search_offers_normalizes_sorts_strips_pii_and_caches():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.headers["Authorization"] == f"Bearer {TEST_DUFFEL_KEY}"
        assert request.headers["Duffel-Version"] == "v2"
        return httpx.Response(
            200,
            json={
                "data": {
                    "id": "orq_1",
                    "offers": [
                        _sample_raw_offer("off_expensive", amount="7890.00"),
                        _sample_raw_offer("off_cheap", amount="4320.50"),
                    ],
                }
            },
        )

    duffel, http = _client_with_handler(handler)
    async with http:
        offers1 = await duffel.search_offers("blr", "goi", date(2026, 12, 20), adults=2)
        offers2 = await duffel.search_offers("BLR", "GOI", date(2026, 12, 20), adults=2)

    assert len(calls) == 1
    assert [o.offer_id for o in offers1] == ["off_cheap", "off_expensive"]
    assert offers1[0].total_amount == "4320.50"
    assert offers1[0].owner_iata == "6E"
    assert offers1[0].slices[0].duration_min == 80
    assert offers1[0].slices[0].flight_numbers == ["6E-204"]
    assert offers1[0].conditions.changeable_before_departure is True
    assert "ShouldBeStripped" not in offers1[0].model_dump_json()
    assert len(offers2) == 2


async def test_search_offers_maps_errors_without_leaking_token():
    def err_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(422, json={"errors": [{"title": "Invalid route"}]})

    duffel, http = _client_with_handler(err_handler)
    async with http:
        with pytest.raises(DuffelBadRequest) as bad:
            await duffel.search_offers("BLR", "GOI", date(2026, 12, 20))
        assert TEST_DUFFEL_KEY not in str(bad.value)

    def busy_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"errors": [{"title": "Upstream overloaded"}]})

    duffel2, http2 = _client_with_handler(busy_handler)
    async with http2:
        with pytest.raises(DuffelUnavailable) as unavail:
            await duffel2.search_offers("BLR", "GOI", date(2026, 12, 20))
        assert TEST_DUFFEL_KEY not in str(unavail.value)

    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    duffel3, http3 = _client_with_handler(timeout_handler)
    async with http3:
        with pytest.raises(DuffelUnavailable):
            await duffel3.get_offer("off_0001")


async def test_get_offer_returns_normalized_or_raises_gone():
    def ok_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": _sample_raw_offer("off_live", amount="4100.00")})

    duffel, http = _client_with_handler(ok_handler)
    async with http:
        offer = await duffel.get_offer("off_live")
        assert offer.offer_id == "off_live"
        assert offer.total_amount == "4100.00"

    def gone_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(410, json={"errors": [{"title": "Offer expired"}]})

    duffel_gone, http_gone = _client_with_handler(gone_handler)
    async with http_gone:
        with pytest.raises(DuffelOfferGone):
            await duffel_gone.get_offer("off_expired")
