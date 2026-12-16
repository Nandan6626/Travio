from datetime import date
import httpx

from app.core.config import Settings
from app.services.planning.ai.nodes import PlanningDeps, check_weather_node
from app.services.planning.ai.state import TripIntent
from app.services.planning.base import PlanRequest
from app.services.weather import OpenMeteoClient, weather_summary_for_code
from tests.planning_fakes import FakeLlm, build_test_ai_settings, make_test_clients
from app.schemas.place import CityOut


async def test_weather_parses_daily_values_and_codes():
    assert weather_summary_for_code(0) == "Clear"
    assert weather_summary_for_code(2) == "Partly cloudy"
    assert weather_summary_for_code(45) == "Foggy"
    assert weather_summary_for_code(63) == "Rain"
    assert weather_summary_for_code(73) == "Snow"
    assert weather_summary_for_code(81) == "Showers"
    assert weather_summary_for_code(95) == "Thunderstorms"
    assert weather_summary_for_code(12) == "Mixed"

    called = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called += 1
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": ["2026-12-20", "2026-12-21"],
                    "temperature_2m_min": [18.5, 19.0],
                    "temperature_2m_max": [28.0, 27.5],
                    "precipitation_probability_max": [15, 80],
                    "weather_code": [0, 61],
                }
            },
        )

    client = OpenMeteoClient(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        settings=Settings(open_meteo_base_url="https://api.open-meteo.com"),
        clock=lambda: date(2026, 12, 16),
    )

    forecasts = await client.daily_forecast(15.49, 73.82, date(2026, 12, 20), 2)
    assert called == 1
    assert forecasts is not None
    assert len(forecasts) == 2
    assert forecasts[0].summary == "Clear"
    assert forecasts[0].source == "open-meteo"
    assert forecasts[1].summary == "Rain"
    assert forecasts[1].rain_chance_pct == 80.0


async def test_weather_skips_http_when_no_start_date_or_too_far():
    called = 0

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal called
        called += 1
        return httpx.Response(500)

    client = OpenMeteoClient(
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        settings=Settings(),
        clock=lambda: date(2026, 12, 16),
    )

    assert await client.daily_forecast(15.49, 73.82, None, 2) is None
    assert await client.daily_forecast(15.49, 73.82, date(2027, 1, 15), 2) is None
    assert called == 0


async def test_check_weather_node_adds_rain_warning():
    settings = build_test_ai_settings()
    fixed_today = date(2026, 12, 16)

    def weather_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": ["2026-12-18", "2026-12-19"],
                    "temperature_2m_min": [22.0, 21.0],
                    "temperature_2m_max": [29.0, 28.0],
                    "precipitation_probability_max": [75, 20],
                    "weather_code": [63, 1],
                }
            },
        )

    geo, osrm, weather = make_test_clients(
        settings,
        weather_handler=weather_handler,
        clock=lambda: fixed_today,
    )

    async def report(_s: str, _p: int) -> None:
        return None

    deps = PlanningDeps(
        llm=FakeLlm([]),
        geoapify=geo,
        osrm=osrm,
        weather=weather,
        settings=settings,
        report=report,
        clock=lambda: fixed_today,
    )
    out = await check_weather_node(
        {
            "request": PlanRequest(session_id=None, user_id=None, prompt="Goa"),  # type: ignore[arg-type]
            "intent": TripIntent(destination="Goa", num_days=2, start_date=date(2026, 12, 18)),
            "city": CityOut(name="Goa", formatted="Goa, India", lat=15.49, lon=73.82, place_id="p1"),
            "warnings": [],
            "assumptions": [],
        },
        deps,
    )
    assert out["weather"] is not None
    assert any("Day 1: high chance of rain" in w for w in out["warnings"])
