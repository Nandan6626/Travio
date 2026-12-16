import logging
import httpx
import pytest

from app.api.deps import (
    _geocode_cache,
    _places_cache,
    _places_limiter,
    get_geoapify_client,
)
from app.core.config import get_settings
from app.main import app
from app.schemas.place import Category
from app.services.geoapify import CATEGORY_MAP, GeoapifyClient

TEST_GEOAPIFY_KEY = "super-secret-geoapify-key-12345"
SAMPLE_CITY_ID = "51a943c323a42a534059d17347f53c9c2840f00101f901a7df250000000000c00208"
SAMPLE_PLACE_ID = "51f9c2840f00101f901a7df250000000000c00208abcdef1234567890"


def _assert_key_absent(response: httpx.Response) -> None:
    assert TEST_GEOAPIFY_KEY not in response.text
    for k, v in response.headers.items():
        assert TEST_GEOAPIFY_KEY not in k
        assert TEST_GEOAPIFY_KEY not in v


@pytest.fixture(autouse=True)
async def reset_places_test_state(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEOAPIFY_API_KEY", TEST_GEOAPIFY_KEY)
    monkeypatch.setenv("PLACES_RATE_LIMIT_PER_MINUTE", "30")
    get_settings.cache_clear()
    await _geocode_cache.clear()
    await _places_cache.clear()
    await _places_limiter.clear()
    yield
    await _geocode_cache.clear()
    await _places_cache.clear()
    await _places_limiter.clear()
    app.dependency_overrides.pop(get_geoapify_client, None)
    get_settings.cache_clear()


def _install_fake_geoapify(handler):
    calls: list[httpx.Request] = []

    def wrapped(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    transport = httpx.MockTransport(wrapped)
    fake_http = httpx.AsyncClient(
        base_url="https://api.geoapify.com",
        transport=transport,
    )

    def override_client():
        return GeoapifyClient(
            http_client=fake_http,
            settings=get_settings(),
            geocode_cache=_geocode_cache,
            places_cache=_places_cache,
        )

    app.dependency_overrides[get_geoapify_client] = override_client
    return calls, fake_http


async def test_search_mysuru_food_maps_results_and_skips_unnamed(
    client: httpx.AsyncClient,
    make_token,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/geocode/search":
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "name": "Mysuru",
                            "city": "Mysuru",
                            "formatted": "Mysuru, Karnataka, India",
                            "lat": 12.2958,
                            "lon": 76.6394,
                            "place_id": SAMPLE_CITY_ID,
                            "rank": {"confidence": 0.95},
                        }
                    ]
                },
            )
        if request.url.path == "/v2/places":
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "properties": {
                                "place_id": SAMPLE_PLACE_ID,
                                "name": "Mylari Dosa",
                                "categories": ["catering.restaurant"],
                                "lat": 12.3022,
                                "lon": 76.6637,
                                "address_line2": "Nazarbad, Mysuru",
                                "city": "Mysuru",
                            }
                        },
                        {
                            "properties": {
                                "place_id": "51000000000000000000000000000000",
                                "categories": ["catering.cafe"],
                                "lat": 12.31,
                                "lon": 76.65,
                            }
                        },
                    ]
                },
            )
        return httpx.Response(404)

    calls, fake_http = _install_fake_geoapify(handler)
    try:
        token = make_token()
        res = await client.get(
            "/api/v1/places/search?city=Mysuru&category=food&limit=20&offset=0",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        await fake_http.aclose()

    assert res.status_code == 200
    _assert_key_absent(res)
    assert res.headers.get("cache-control") == "private, max-age=300"
    data = res.json()
    assert data["city"]["name"] == "Mysuru"
    assert data["category"] == "food"
    assert len(data["results"]) == 1
    assert data["results"][0]["name"] == "Mylari Dosa"

    places_call = [c for c in calls if c.url.path == "/v2/places"][0]
    assert places_call.url.params["categories"] == "catering.restaurant,catering.cafe"
    assert places_call.url.params["filter"] == f"place:{SAMPLE_CITY_ID}"


async def test_unknown_city_returns_404(client: httpx.AsyncClient, make_token):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": []})

    _, fake_http = _install_fake_geoapify(handler)
    try:
        res = await client.get(
            "/api/v1/places/search?city=Xyzabcville&category=food",
            headers={"Authorization": f"Bearer {make_token()}"},
        )
    finally:
        await fake_http.aclose()

    assert res.status_code == 404
    assert res.json() == {"detail": "City not found"}
    _assert_key_absent(res)


async def test_missing_geoapify_key_returns_503_without_calling_upstream(
    client: httpx.AsyncClient,
    make_token,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("GEOAPIFY_API_KEY", "")
    get_settings.cache_clear()

    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("Should not call Geoapify when key is missing")

    calls, fake_http = _install_fake_geoapify(handler)
    try:
        res = await client.get(
            "/api/v1/places/search?city=Mysuru",
            headers={"Authorization": f"Bearer {make_token()}"},
        )
    finally:
        await fake_http.aclose()

    assert res.status_code == 503
    assert res.json() == {"detail": "Place search is not set up"}
    assert len(calls) == 0


async def test_geoapify_upstream_errors_and_rejected_key_never_leak(
    client: httpx.AsyncClient,
    make_token,
    caplog: pytest.LogCaptureFixture,
):
    token = make_token()

    # 1. Upstream 500 -> 503
    _, fake_500 = _install_fake_geoapify(lambda _req: httpx.Response(500))
    try:
        res_500 = await client.get(
            "/api/v1/places/search?city=Mysuru",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        await fake_500.aclose()
    assert res_500.status_code == 503
    assert res_500.json() == {"detail": "Place search is busy. Please try again."}
    _assert_key_absent(res_500)

    # 2. Timeout -> 503
    def timeout_handler(req: httpx.Request):
        raise httpx.ReadTimeout("timed out", request=req)

    _, fake_timeout = _install_fake_geoapify(timeout_handler)
    try:
        res_timeout = await client.get(
            "/api/v1/places/search?city=Mysuru",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        await fake_timeout.aclose()
    assert res_timeout.status_code == 503
    assert res_timeout.json() == {"detail": "Place search is busy. Please try again."}
    _assert_key_absent(res_timeout)

    # 3. 401 key rejected -> 503 + ERROR log without key
    caplog.clear()
    with caplog.at_level(logging.ERROR):
        _, fake_401 = _install_fake_geoapify(lambda _req: httpx.Response(401))
        try:
            res_401 = await client.get(
                "/api/v1/places/search?city=Mysuru",
                headers={"Authorization": f"Bearer {token}"},
            )
        finally:
            await fake_401.aclose()

    assert res_401.status_code == 503
    assert res_401.json() == {"detail": "Place search is busy. Please try again."}
    _assert_key_absent(res_401)
    assert any(
        rec.levelno == logging.ERROR and "Geoapify key rejected" in rec.message
        for rec in caplog.records
    )
    assert TEST_GEOAPIFY_KEY not in caplog.text


async def test_second_identical_search_uses_cache(
    client: httpx.AsyncClient,
    make_token,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/geocode/search":
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "name": "Mysuru",
                            "formatted": "Mysuru, Karnataka",
                            "lat": 12.2958,
                            "lon": 76.6394,
                            "place_id": SAMPLE_CITY_ID,
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"features": []})

    calls, fake_http = _install_fake_geoapify(handler)
    try:
        token = make_token()
        first = await client.get(
            "/api/v1/places/search?city=Mysuru&category=food",
            headers={"Authorization": f"Bearer {token}"},
        )
        call_count_after_first = len(calls)
        second = await client.get(
            "/api/v1/places/search?city=Mysuru&category=food",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        await fake_http.aclose()

    assert first.status_code == 200
    assert second.status_code == 200
    assert call_count_after_first == 2
    assert len(calls) == call_count_after_first


async def test_places_requires_auth(client: httpx.AsyncClient):
    res = await client.get("/api/v1/places/search?city=Mysuru")
    assert res.status_code == 401
    assert res.json() == {"detail": "Not authenticated"}


@pytest.mark.parametrize(
    "query",
    [
        "city=Mysuru&category=pubs",
        "city=Mysuru&limit=51",
        "city=Mysuru&offset=-1",
        "city=",
        "city=a",
    ],
)
async def test_places_search_validation_returns_422(
    client: httpx.AsyncClient,
    make_token,
    query: str,
):
    res = await client.get(
        f"/api/v1/places/search?{query}",
        headers={"Authorization": f"Bearer {make_token()}"},
    )
    assert res.status_code == 422


async def test_places_rate_limit_returns_429_with_retry_after(
    client: httpx.AsyncClient,
    make_token,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("PLACES_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()

    _, fake_http = _install_fake_geoapify(
        lambda _req: httpx.Response(200, json={"results": []})
    )
    try:
        token = make_token()
        for _ in range(3):
            res = await client.get(
                "/api/v1/places/search?city=UnknownCity",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert res.status_code == 404

        limited = await client.get(
            "/api/v1/places/search?city=UnknownCity",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        await fake_http.aclose()

    assert limited.status_code == 429
    assert limited.headers.get("retry-after")
    _assert_key_absent(limited)


async def test_place_details_maps_fields_drops_unsafe_urls_and_validates_id(
    client: httpx.AsyncClient,
    make_token,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("id") == SAMPLE_PLACE_ID:
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "properties": {
                                "feature_type": "details",
                                "place_id": SAMPLE_PLACE_ID,
                                "name": "Royal Orchid Metropole",
                                "categories": ["accommodation.hotel"],
                                "lat": 12.313,
                                "lon": 76.642,
                                "address_line2": "Jhansi Rani Lakshmi Bai Rd, Mysuru",
                                "city": "Mysuru",
                                "website": "https://metropole.example.com",
                                "contact": {"phone": "+91 821 242 5678"},
                                "opening_hours": "Mo-Su 00:00-24:00",
                                "description": "Heritage hotel in Mysuru.",
                            }
                        }
                    ]
                },
            )
        if request.url.params.get("id") == "51badwebsite0000000000000001":
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "properties": {
                                "feature_type": "details",
                                "place_id": "51badwebsite0000000000000001",
                                "name": "Unsafe Site Spot",
                                "categories": ["catering.cafe"],
                                "lat": 12.31,
                                "lon": 76.65,
                                "website": "javascript:alert(1)",
                            }
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"features": []})

    _, fake_http = _install_fake_geoapify(handler)
    try:
        token = make_token()

        ok = await client.get(
            f"/api/v1/places/{SAMPLE_PLACE_ID}",
            headers={"Authorization": f"Bearer {token}"},
        )
        unsafe = await client.get(
            "/api/v1/places/51badwebsite0000000000000001",
            headers={"Authorization": f"Bearer {token}"},
        )
        bad_id = await client.get(
            "/api/v1/places/abc$",
            headers={"Authorization": f"Bearer {token}"},
        )
        missing = await client.get(
            "/api/v1/places/5100000000000000000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        await fake_http.aclose()

    assert ok.status_code == 200
    _assert_key_absent(ok)
    ok_data = ok.json()
    assert ok_data["website"] == "https://metropole.example.com"
    assert ok_data["phone"] == "+91 821 242 5678"
    assert ok_data["opening_hours"] == "Mo-Su 00:00-24:00"
    assert ok_data["category"] == "stays"

    assert unsafe.status_code == 200
    assert unsafe.json()["website"] is None

    assert bad_id.status_code == 422
    assert missing.status_code == 404


def test_every_category_has_non_empty_geoapify_mapping():
    for cat in Category:
        mapped = CATEGORY_MAP.get(cat, "")
        assert isinstance(mapped, str)
        assert mapped.strip() != ""
