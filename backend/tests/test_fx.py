from decimal import Decimal
import httpx

from app.core.config import Settings
from app.services.cache import TTLCache
from app.services.fx import FxClient


def _fx_with_handler(handler, *, cache_hours: int = 12, stale_days: int = 7):
    calls: list[httpx.Request] = []

    def wrapped(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    http = httpx.AsyncClient(
        base_url="https://api.frankfurter.dev",
        transport=httpx.MockTransport(wrapped),
    )
    settings = Settings(fx_cache_hours=cache_hours, fx_stale_days=stale_days)
    fresh = TTLCache(maxsize=20, ttl=3600)
    stale = TTLCache(maxsize=20, ttl=86400)
    client = FxClient(http, settings, fresh_cache=fresh, stale_cache=stale)
    return client, http, fresh, calls


async def test_fx_parses_decimal_rates_caches_and_converts_direction_correctly():
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/latest"
        assert request.url.params.get("base") == "INR"
        return httpx.Response(
            200,
            json={
                "amount": 1.0,
                "base": "INR",
                "date": "2026-12-17",
                "rates": {"GBP": 0.0095, "USD": 0.0118},
            },
        )

    fx, http, _, calls = _fx_with_handler(ok_handler)
    async with http:
        # Same currency makes zero HTTP calls and preserves Decimal
        same_amt, same_info = await fx.convert(Decimal("500.00"), "INR", "INR")
        assert isinstance(same_amt, Decimal)
        assert same_amt == Decimal("500.00")
        assert same_info["rate"] == Decimal("1")
        assert len(calls) == 0

        # Base INR, 1 INR = 0.0095 GBP -> 100 GBP = 100 / 0.0095 = 10526.32 INR
        gbp_amt, gbp_info = await fx.convert(Decimal("100.00"), "GBP", "INR")
        # Base INR, 1 INR = 0.0118 USD -> 100 USD = 100 / 0.0118 = 8474.58 INR
        usd_amt, usd_info = await fx.convert(Decimal("100.00"), "USD", "INR")

    assert len(calls) == 1  # cached hit for second conversion
    assert isinstance(gbp_amt, Decimal)
    assert gbp_amt == Decimal("10526.32")
    assert gbp_info["stale"] is False
    assert gbp_info["date"] == "2026-12-17"
    assert isinstance(usd_amt, Decimal)
    assert usd_amt == Decimal("8474.58")
    assert usd_info["rate"] > Decimal("80")


async def test_fx_falls_back_to_stale_on_error_and_returns_none_when_empty():
    state = {"fail": False}

    def flaky_handler(_request: httpx.Request) -> httpx.Response:
        if state["fail"]:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "base": "INR",
                "date": "2026-12-16",
                "rates": {"USD": 0.0125},
            },
        )

    fx, http, fresh_cache, calls = _fx_with_handler(flaky_handler)
    async with http:
        r1 = await fx.rates("INR")
        assert r1 is not None
        assert r1.stale is False

        # Expire fresh cache, then trigger upstream failure -> falls back to stale cache
        await fresh_cache.clear()
        state["fail"] = True
        amt_stale, info_stale = await fx.convert(Decimal("10.00"), "USD", "INR")
        assert amt_stale == Decimal("800.00")
        assert info_stale["stale"] is True
        assert info_stale["date"] == "2026-12-16"

        # Unknown base with no stale data returns None
        unknown_amt, unknown_info = await fx.convert(Decimal("10.00"), "ZZZ", "EUR")
        assert unknown_amt is None
        assert unknown_info["rate"] is None
    assert len(calls) == 3
