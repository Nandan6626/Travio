from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import logging
import re
from typing import Literal
import httpx

from app.core.config import Settings
from app.schemas.travel import (
    FlightConditionsOut,
    FlightOfferOut,
    FlightSliceOut,
)
from app.services.cache import TTLCache

logger = logging.getLogger(__name__)

_ISO_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


class DuffelNotConfigured(Exception):
    """Raised when DUFFEL_API_KEY is missing or rejected."""


class DuffelLiveTokenRefused(DuffelNotConfigured):
    """Raised when a non-test Duffel token is supplied while DUFFEL_ALLOW_LIVE is false."""


class DuffelUnavailable(Exception):
    """Raised when Duffel cannot be reached or returns a transient error."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class DuffelOfferGone(Exception):
    """Raised when a Duffel offer ID has expired or no longer exists."""

    def __init__(self, reason: str = "This flight offer has expired or is no longer available."):
        super().__init__(reason)
        self.reason = reason


class DuffelBadRequest(Exception):
    """Raised when Duffel rejects the search request as invalid."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        return ensure_utc(datetime.fromisoformat(normalized))
    except ValueError:
        return None


def _parse_iso_duration_min(value: str | None) -> int | None:
    if not value or not isinstance(value, str):
        return None
    match = _ISO_DURATION_RE.match(value.strip())
    if not match:
        return None
    days = int(match.group("days") or 0)
    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes") or 0)
    seconds = int(match.group("seconds") or 0)
    total_min = days * 1440 + hours * 60 + minutes + (1 if seconds >= 30 else 0)
    return total_min


def is_duffel_token_live_rejected(settings: Settings) -> bool:
    """Return True if a non-empty key is non-test while live mode is disabled."""
    key = settings.duffel_api_key.strip()
    return bool(key) and not key.startswith("duffel_test_") and not settings.duffel_allow_live


def parse_duffel_offer(
    raw: dict,
    *,
    now: datetime | None = None,
) -> FlightOfferOut:
    """Normalize a raw Duffel v2 offer dict into FlightOfferOut without PII."""
    current = ensure_utc(now or datetime.now(timezone.utc))
    offer_id = str(raw["id"])
    owner = raw.get("owner") or {}
    owner_iata = owner.get("iata_code")
    owner_name = str(owner.get("name") or owner_iata or "Airline")

    raw_amount = str(raw.get("total_amount") or "0")
    try:
        amount_dec = Decimal(raw_amount)
        amount_str = f"{amount_dec:.2f}"
    except (InvalidOperation, ValueError):
        amount_str = raw_amount

    currency = str(raw.get("total_currency") or "INR").upper()
    expires_at = _parse_iso_datetime(raw.get("expires_at")) or current
    expired = expires_at <= current

    slices_out: list[FlightSliceOut] = []
    for raw_slice in raw.get("slices") or []:
        segments = raw_slice.get("segments") or []
        seg_first = segments[0] if segments else {}
        seg_last = segments[-1] if segments else {}

        origin_obj = raw_slice.get("origin") or {}
        dest_obj = raw_slice.get("destination") or {}
        origin_iata = str(
            origin_obj.get("iata_code")
            or (seg_first.get("origin") or {}).get("iata_code")
            or ""
        ).upper()
        dest_iata = str(
            dest_obj.get("iata_code")
            or (seg_last.get("destination") or {}).get("iata_code")
            or ""
        ).upper()

        carrier_names: list[str] = []
        op_names: list[str] = []
        flight_numbers: list[str] = []
        for seg in segments:
            mkt = seg.get("marketing_carrier") or {}
            op = seg.get("operating_carrier") or {}
            mkt_name = mkt.get("name") or mkt.get("iata_code")
            op_name = op.get("name") or op.get("iata_code")
            if mkt_name and mkt_name not in carrier_names:
                carrier_names.append(str(mkt_name))
            if op_name and op_name not in op_names:
                op_names.append(str(op_name))
            mkt_code = mkt.get("iata_code") or op.get("iata_code") or ""
            flt_num = seg.get("marketing_carrier_flight_number") or seg.get("operating_carrier_flight_number")
            if mkt_code and flt_num:
                flight_numbers.append(f"{mkt_code}-{flt_num}")
            elif flt_num:
                flight_numbers.append(str(flt_num))

        if not carrier_names and owner_name:
            carrier_names = [owner_name]

        duration_str = raw_slice.get("duration")
        slices_out.append(
            FlightSliceOut(
                origin_iata=origin_iata,
                destination_iata=dest_iata,
                departure_at=_parse_iso_datetime(seg_first.get("departing_at")),
                arrival_at=_parse_iso_datetime(seg_last.get("arriving_at")),
                duration=duration_str,
                duration_min=_parse_iso_duration_min(duration_str),
                stops=max(0, len(segments) - 1),
                carrier_names=carrier_names,
                operating_carrier_names=op_names,
                flight_numbers=flight_numbers,
            )
        )

    cond = raw.get("conditions") or {}
    refund = cond.get("refund_before_departure")
    change = cond.get("change_before_departure")
    conditions_out = FlightConditionsOut(
        refundable_before_departure=refund.get("allowed") if isinstance(refund, dict) else None,
        changeable_before_departure=change.get("allowed") if isinstance(change, dict) else None,
    )

    return FlightOfferOut(
        offer_id=offer_id,
        live_mode=bool(raw.get("live_mode", False)),
        owner_name=owner_name,
        owner_iata=str(owner_iata).upper() if owner_iata else None,
        total_amount=amount_str,
        total_currency=currency,
        expires_at=expires_at,
        expired=expired,
        available=not expired,
        slices=slices_out,
        conditions=conditions_out,
    )


def _offer_sort_key(offer: FlightOfferOut) -> float:
    try:
        return float(offer.total_amount)
    except ValueError:
        return float("inf")


def _extract_safe_error_message(response: httpx.Response, default_msg: str) -> str:
    try:
        payload = response.json()
        errors = payload.get("errors") or []
        if errors and isinstance(errors[0], dict):
            msg = errors[0].get("message") or errors[0].get("title")
            if msg and isinstance(msg, str) and len(msg) <= 180:
                return msg
    except ValueError:
        pass
    return default_msg


class DuffelClient:
    """Async wrapper around Duffel Flights v2 API restricted to test mode by default."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings,
        *,
        search_cache: TTLCache,
    ):
        self._http = http_client
        self._settings = settings
        self._search_cache = search_cache
        if is_duffel_token_live_rejected(settings):
            raise DuffelLiveTokenRefused(
                "Live Duffel API keys are disabled while DUFFEL_ALLOW_LIVE is false."
            )

    def _require_key(self) -> str:
        key = self._settings.duffel_api_key.strip()
        if not key:
            raise DuffelNotConfigured("Flight search is not set up")
        if is_duffel_token_live_rejected(self._settings):
            raise DuffelLiveTokenRefused(
                "Live Duffel API keys are disabled while DUFFEL_ALLOW_LIVE is false."
            )
        return key

    def _headers(self, *, json_body: bool = False) -> dict[str, str]:
        key = self._require_key()
        headers = {
            "Authorization": f"Bearer {key}",
            "Duffel-Version": self._settings.duffel_version,
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    async def search_offers(
        self,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date | None = None,
        *,
        adults: int = 1,
        cabin_class: Literal["economy", "premium_economy", "business", "first"] = "economy",
        max_results: int = 15,
    ) -> list[FlightOfferOut]:
        """Search flight offers via Duffel Offer Requests API and cache normalized offers."""
        self._require_key()
        orig = origin.strip().upper()
        dest = destination.strip().upper()
        cache_key = (
            f"search:{orig}:{dest}:{departure_date.isoformat()}:"
            f"{return_date.isoformat() if return_date else ''}:{adults}:{cabin_class}"
        )
        cached = await self._search_cache.get(cache_key)
        if cached is not None:
            now = datetime.now(timezone.utc)
            refreshed: list[FlightOfferOut] = []
            for item in cached:
                offer = FlightOfferOut.model_validate(item)
                is_exp = ensure_utc(offer.expires_at) <= now
                refreshed.append(
                    offer.model_copy(update={"expired": is_exp, "available": not is_exp})
                )
            return refreshed

        slices = [
            {
                "origin": orig,
                "destination": dest,
                "departure_date": departure_date.isoformat(),
            }
        ]
        if return_date is not None:
            slices.append(
                {
                    "origin": dest,
                    "destination": orig,
                    "departure_date": return_date.isoformat(),
                }
            )

        payload = {
            "data": {
                "slices": slices,
                "passengers": [{"type": "adult"} for _ in range(adults)],
                "cabin_class": cabin_class,
                "max_connections": 1,
            }
        }

        try:
            response = await self._http.post(
                "/air/offer_requests",
                params={
                    "return_offers": "true",
                    "supplier_timeout": str(self._settings.duffel_supplier_timeout_ms),
                },
                json=payload,
                headers=self._headers(json_body=True),
            )
        except httpx.TimeoutException as exc:
            logger.warning("Duffel search_offers timeout (%s->%s)", orig, dest)
            raise DuffelUnavailable("Flight search timed out. Please try again.") from exc
        except httpx.RequestError as exc:
            logger.warning("Duffel search_offers network error: %s", type(exc).__name__)
            raise DuffelUnavailable("Could not reach flight search right now.") from exc

        if response.status_code in (401, 403):
            logger.error("Duffel search_offers rejected credentials with status %s", response.status_code)
            raise DuffelNotConfigured("Flight search is not authorized")
        if response.status_code in (400, 422):
            raise DuffelBadRequest(
                _extract_safe_error_message(response, "Invalid flight search parameters")
            )
        if response.status_code == 429 or response.status_code >= 500:
            raise DuffelUnavailable("Flight search service is temporarily busy")
        if response.status_code >= 400:
            raise DuffelUnavailable("Flight search failed")

        try:
            data = response.json()
        except ValueError as exc:
            raise DuffelUnavailable("Unexpected response from flight search") from exc

        raw_offers = (data.get("data") or {}).get("offers") or []
        now = datetime.now(timezone.utc)
        parsed: list[FlightOfferOut] = []
        for raw_offer in raw_offers:
            if not isinstance(raw_offer, dict) or not raw_offer.get("id"):
                continue
            parsed.append(parse_duffel_offer(raw_offer, now=now))

        parsed.sort(key=_offer_sort_key)
        top_offers = parsed[:max_results]
        await self._search_cache.set(
            cache_key, [offer.model_dump(mode="json") for offer in top_offers]
        )
        return top_offers

    async def get_offer(self, offer_id: str) -> FlightOfferOut:
        """Fetch and normalize the latest offer state from Duffel by ID."""
        self._require_key()
        cleaned_id = offer_id.strip()
        try:
            response = await self._http.get(
                f"/air/offers/{cleaned_id}",
                headers=self._headers(),
            )
        except httpx.TimeoutException as exc:
            raise DuffelUnavailable("Flight check timed out. Please try again.") from exc
        except httpx.RequestError as exc:
            logger.warning("Duffel get_offer network error: %s", type(exc).__name__)
            raise DuffelUnavailable("Could not reach flight search right now.") from exc

        if response.status_code in (401, 403):
            raise DuffelNotConfigured("Flight search is not authorized")
        if response.status_code in (404, 410):
            raise DuffelOfferGone("This flight offer has expired or is no longer available.")
        if response.status_code == 422:
            raise DuffelOfferGone(
                _extract_safe_error_message(
                    response,
                    "This flight offer is no longer available.",
                )
            )
        if response.status_code == 429 or response.status_code >= 500:
            raise DuffelUnavailable("Flight search service is temporarily busy")
        if response.status_code >= 400:
            raise DuffelUnavailable("Could not refresh flight offer")

        try:
            payload = response.json()
        except ValueError as exc:
            raise DuffelUnavailable("Unexpected response from flight search") from exc

        raw_offer = payload.get("data")
        if not isinstance(raw_offer, dict) or not raw_offer.get("id"):
            raise DuffelOfferGone("This flight offer is no longer available.")
        return parse_duffel_offer(raw_offer)
