from collections.abc import Callable
from datetime import date, timedelta
import logging
import httpx

from app.core.config import Settings
from app.schemas.itinerary import Weather

logger = logging.getLogger(__name__)

_OPEN_METEO_TIMEOUT_SECONDS = 8.0
_MAX_FORECAST_DAYS_AHEAD = 16


def weather_summary_for_code(code: int | None) -> str:
    """Map WMO weather interpretation codes to short English summaries."""
    if code is None:
        return "Mixed"
    if code == 0:
        return "Clear"
    if code in (1, 2, 3):
        return "Partly cloudy"
    if code in (45, 48):
        return "Foggy"
    if 51 <= code <= 67:
        return "Rain"
    if 71 <= code <= 77:
        return "Snow"
    if 80 <= code <= 82:
        return "Showers"
    if 95 <= code <= 99:
        return "Thunderstorms"
    return "Mixed"


class OpenMeteoClient:
    """Async adapter for Open-Meteo daily forecasts."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings,
        clock: Callable[[], date] = date.today,
    ) -> None:
        self.http_client = http_client
        self.settings = settings
        self.clock = clock

    async def daily_forecast(
        self,
        lat: float,
        lon: float,
        start_date: date | None,
        days: int,
    ) -> list[Weather] | None:
        """Fetch daily Weather entries if start_date is set and ends within 16 days."""
        if start_date is None or days < 1:
            return None

        today = self.clock()
        end_date = start_date + timedelta(days=days - 1)
        if start_date < today or end_date > today + timedelta(days=_MAX_FORECAST_DAYS_AHEAD):
            return None

        base_url = self.settings.open_meteo_base_url.strip().rstrip("/")
        url = f"{base_url}/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
            "timezone": "auto",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        }

        try:
            response = await self.http_client.get(
                url,
                params=params,
                headers={"User-Agent": self.settings.outbound_user_agent},
                timeout=_OPEN_METEO_TIMEOUT_SECONDS,
            )
        except httpx.TimeoutException:
            logger.warning("Open-Meteo timeout")
            return None
        except httpx.RequestError as exc:
            logger.warning("Open-Meteo request error err=%s", type(exc).__name__)
            return None

        if response.status_code >= 400:
            logger.warning("Open-Meteo HTTP error status=%s", response.status_code)
            return None

        try:
            payload = response.json()
        except ValueError:
            logger.warning("Open-Meteo returned invalid JSON")
            return None

        daily = payload.get("daily") if isinstance(payload, dict) else None
        if not isinstance(daily, dict):
            return None

        tmax = daily.get("temperature_2m_max")
        tmin = daily.get("temperature_2m_min")
        rain = daily.get("precipitation_probability_max")
        codes = daily.get("weather_code")
        if not all(isinstance(col, list) and len(col) >= days for col in (tmax, tmin, rain, codes)):
            return None

        forecasts: list[Weather] = []
        for idx in range(days):
            raw_min = tmin[idx]
            raw_max = tmax[idx]
            raw_rain = rain[idx]
            raw_code = codes[idx]
            if not isinstance(raw_min, (int, float)) or not isinstance(raw_max, (int, float)):
                return None

            rain_pct = 0.0 if raw_rain is None else max(0.0, min(100.0, float(raw_rain)))
            code_int = int(raw_code) if isinstance(raw_code, (int, float)) else None
            forecasts.append(
                Weather(
                    summary=weather_summary_for_code(code_int),
                    temp_min_c=float(raw_min),
                    temp_max_c=float(raw_max),
                    rain_chance_pct=rain_pct,
                    source="open-meteo",
                )
            )
        return forecasts
