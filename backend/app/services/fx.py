from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import logging
import httpx

from app.core.config import Settings
from app.services.cache import TTLCache

logger = logging.getLogger(__name__)

TWO_PLACES = Decimal("0.01")


def q2(value: Decimal) -> Decimal:
    """Round a Decimal value to 2 decimal places using HALF_UP."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def to_decimal(value: Decimal | int | float | str) -> Decimal:
    """Safely convert numeric or string values to Decimal via string representation."""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


@dataclass(frozen=True)
class FxRates:
    """Exchange rate table quoted against `base` currency (1 base = rates[target])."""

    base: str
    date: str
    rates: dict[str, Decimal]
    stale: bool = False


class FxClient:
    """Async Frankfurter ECB exchange-rate adapter with fresh and stale fallback caches."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings,
        *,
        fresh_cache: TTLCache | None = None,
        stale_cache: TTLCache | None = None,
    ):
        self._http = http_client
        self._settings = settings
        self._fresh_cache = fresh_cache or TTLCache(
            maxsize=50,
            ttl=max(60, settings.fx_cache_hours * 3600),
        )
        self._stale_cache = stale_cache or TTLCache(
            maxsize=50,
            ttl=max(60, settings.fx_stale_days * 86400),
        )

    async def rates(self, base: str) -> FxRates | None:
        """Fetch latest ECB rates for `base` currency, falling back up to 7 days stale cache."""
        base_upper = base.strip().upper()
        if len(base_upper) != 3:
            return None

        now = datetime.now(timezone.utc)
        fresh_entry = await self._fresh_cache.get(base_upper)
        if fresh_entry is not None:
            fetched_at, fx_rates = fresh_entry
            if now - fetched_at <= timedelta(hours=self._settings.fx_cache_hours):
                return fx_rates

        try:
            response = await self._http.get(
                "/v1/latest",
                params={"base": base_upper},
            )
            if response.status_code != 200:
                logger.warning("FX upstream returned status %s for base=%s", response.status_code, base_upper)
                return await self._get_stale(base_upper, now)

            payload = json.loads(response.text, parse_float=Decimal)
        except (httpx.TimeoutException, httpx.RequestError, ValueError, TypeError) as exc:
            logger.warning("FX lookup failed (%s) for base=%s", type(exc).__name__, base_upper)
            return await self._get_stale(base_upper, now)

        raw_rates = payload.get("rates")
        rate_date = payload.get("date")
        if not isinstance(raw_rates, dict) or not isinstance(rate_date, str):
            return await self._get_stale(base_upper, now)

        parsed_rates: dict[str, Decimal] = {}
        for code, val in raw_rates.items():
            if not isinstance(code, str) or len(code.strip()) != 3:
                continue
            try:
                dec_val = val if isinstance(val, Decimal) else Decimal(str(val))
            except (InvalidOperation, ValueError):
                continue
            if dec_val > Decimal("0"):
                parsed_rates[code.strip().upper()] = dec_val

        if not parsed_rates:
            return await self._get_stale(base_upper, now)

        result = FxRates(
            base=base_upper,
            date=rate_date.strip(),
            rates=parsed_rates,
            stale=False,
        )
        await self._fresh_cache.set(base_upper, (now, result))
        await self._stale_cache.set(base_upper, (now, result))
        return result

    async def _get_stale(self, base_upper: str, now: datetime) -> FxRates | None:
        stale_entry = await self._stale_cache.get(base_upper)
        if stale_entry is None:
            return None
        fetched_at, cached = stale_entry
        if now - fetched_at > timedelta(days=self._settings.fx_stale_days):
            return None
        return FxRates(
            base=cached.base,
            date=cached.date,
            rates=cached.rates,
            stale=True,
        )

    @staticmethod
    def convert_from_rates(
        amount: Decimal | int | float | str,
        from_currency: str,
        to_currency: str,
        fx_rates: FxRates | None,
    ) -> tuple[Decimal | None, dict]:
        """Convert `amount` in `from_currency` into `to_currency` using pre-fetched `fx_rates`.

        Direction note:
        Frankfurter `/v1/latest?base=TO` returns `rates[FROM]` meaning:
            1 unit of TO = rates[FROM] units of FROM.
        Therefore, to convert FROM -> TO we divide by `rates[FROM]`:
            converted_in_TO = amount_in_FROM / rates[FROM]
        For example, if `base = INR` and `rates["GBP"] = 0.0095`,
        100 GBP = 100 / 0.0095 = 10526.32 INR (effective rate ~105.2632 INR per 1 GBP).
        """
        amt = to_decimal(amount)
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()

        if src == dst:
            return q2(amt), {"rate": Decimal("1"), "date": None, "stale": False}

        if fx_rates is None or fx_rates.base != dst:
            return None, {"rate": None, "date": fx_rates.date if fx_rates else None, "stale": fx_rates.stale if fx_rates else False}

        foreign_per_base = fx_rates.rates.get(src)
        if foreign_per_base is None or foreign_per_base <= Decimal("0"):
            return None, {"rate": None, "date": fx_rates.date, "stale": fx_rates.stale}

        converted = q2(amt / foreign_per_base)
        effective_rate = (Decimal("1") / foreign_per_base).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_UP
        )
        return converted, {
            "rate": effective_rate,
            "date": fx_rates.date,
            "stale": fx_rates.stale,
        }

    async def convert(
        self,
        amount: Decimal | int | float | str,
        from_currency: str,
        to_currency: str,
    ) -> tuple[Decimal | None, dict]:
        """Convert `amount` from `from_currency` into `to_currency` without calling FX for equal currencies."""
        amt = to_decimal(amount)
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if src == dst:
            return q2(amt), {"rate": Decimal("1"), "date": None, "stale": False}
        fx_rates = await self.rates(dst)
        return self.convert_from_rates(amt, src, dst, fx_rates)
