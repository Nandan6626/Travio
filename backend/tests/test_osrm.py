import httpx

from app.core.config import Settings
from app.services.cache import TTLCache
from app.services.osrm import OsrmClient, haversine_minutes


def _settings(**overrides) -> Settings:
    defaults = {
        "osrm_base_url": "https://router.project-osrm.org",
        "osrm_profile": "driving",
        "outbound_user_agent": "TravioTest/1.0",
    }
    defaults.update(overrides)
    return Settings(**defaults)


async def test_osrm_parses_geometry_legs_distance_and_caches():
    seen_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        return httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "distance": 4260.0,
                        "duration": 790.0,
                        "legs": [{"duration": 610.0}, {"duration": 180.0}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [
                                [76.6552012, 12.3052012],
                                [76.6540000, 12.3080000],
                                [76.6527011, 12.3110011],
                                [76.6730011, 12.2724011],
                            ],
                        },
                    }
                ],
            },
        )

    client = OsrmClient(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        settings=_settings(),
        cache=TTLCache(maxsize=50, ttl=300),
        min_interval_seconds=0.0,
    )
    points = [(12.3052, 76.6552), (12.3110, 76.6527), (12.2724, 76.6730)]

    first = await client.route(points)
    second = await client.route(points)
    legs_only = await client.leg_durations(points)

    assert first is not None
    assert first.legs_min == [11, 3]
    assert first.distance_km == 4.3
    assert first.duration_min == 14
    assert len(first.coordinates) >= 2
    assert first.coordinates[0] == [76.6552, 12.3052]
    assert second == first
    assert legs_only == [11, 3]

    assert len(seen_requests) == 1
    req = seen_requests[0]
    assert req.headers.get("user-agent") == "TravioTest/1.0"
    assert req.url.params.get("overview") == "simplified"
    assert req.url.params.get("geometries") == "geojson"
    assert req.url.params.get("steps") == "false"
    assert "76.65520,12.30520;76.65270,12.31100;76.67300,12.27240" in req.url.path


async def test_osrm_non_ok_or_network_error_returns_none():
    def non_ok(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": "InvalidQuery"})

    bad_client = OsrmClient(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(non_ok)),
        settings=_settings(),
        min_interval_seconds=0.0,
    )
    assert await bad_client.route([(12.3, 76.6), (12.4, 76.7)]) is None

    def net_err(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=req)

    err_client = OsrmClient(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(net_err)),
        settings=_settings(),
        min_interval_seconds=0.0,
    )
    assert await err_client.route([(12.3, 76.6), (12.4, 76.7)]) is None


def test_haversine_minutes_bounds():
    same = haversine_minutes((12.3052, 76.6552), (12.3052, 76.6552))
    assert same == 5
    far = haversine_minutes((12.2958, 76.6394), (12.9716, 77.5946))
    assert far > 100
