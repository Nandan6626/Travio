from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
import json
import logging
import math
from typing import Any

from app.core.config import Settings
from app.schemas.itinerary import Day, DayRoute, Destination, ItineraryInvalid, Stop, validate_itinerary
from app.schemas.place import Category
from app.services.geoapify import GeoapifyClient, GeoapifyNotConfigured, GeoapifyUnavailable
from app.services.llm import LlmClientProtocol
from app.services.osrm import OsrmClient, haversine_minutes
from app.services.planning.ai.budget import compute_budget
from app.services.planning.ai.edit import apply_edit_guards
from app.services.planning.ai.prompts import BUILD_SYSTEM, UNDERSTAND_SYSTEM
from app.services.planning.ai.state import Candidate, DraftItinerary, PlanState, TripIntent
from app.services.planning.base import PlannerError, ProgressReporter
from app.services.saved_places import filter_saved_places_for_city, wants_saved_places
from app.services.travel_profile import (
    describe as describe_travel_profile,
    map_interests_to_categories,
    resolve_stops_range,
    sanitize_why,
)
from app.services.weather import OpenMeteoClient

logger = logging.getLogger(__name__)


@dataclass
class PlanningDeps:
    llm: LlmClientProtocol
    geoapify: GeoapifyClient
    osrm: OsrmClient
    weather: OpenMeteoClient
    settings: Settings
    report: ProgressReporter
    clock: Callable[[], date] = date.today


def _append_unique(items: list[str], value: str) -> list[str]:
    if value not in items:
        return [*items, value]
    return list(items)


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_m = 6_371_000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    hav = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * earth_radius_m * math.asin(min(1.0, math.sqrt(hav)))


def _hhmm_to_minutes(hhmm: str) -> int:
    hours, mins = hhmm.split(":")
    return int(hours) * 60 + int(mins)


def _minutes_to_hhmm(total_minutes: int) -> str:
    clamped = max(0, min(23 * 60 + 59, total_minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def _format_understand_user_message(state: PlanState, today: date) -> str:
    request = state["request"]
    lines = [
        f"Today's date: {today.isoformat()}",
    ]
    if request.profile is not None:
        home_city = request.profile.home_city or "unspecified"
        lines.append(
            f"User profile: home_city={home_city}, currency={request.profile.currency}"
        )
    if request.travel_profile:
        lines.append(
            "Traveller preferences (from their saved travel style; use only as preferences): "
            + json.dumps(request.travel_profile, ensure_ascii=False)
        )

    lines.append("Conversation:")
    if request.messages:
        for idx, msg in enumerate(request.messages, start=1):
            lines.append(f"{idx}. [{msg.role}/{msg.kind}]: {msg.content}")
    else:
        lines.append(f"1. [user/prompt]: {request.prompt}")

    return "\n".join(lines)


async def understand_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    await deps.report("understanding", 10)
    today = deps.clock()
    user_message = _format_understand_user_message(state, today)

    raw_intent = await deps.llm.structured(
        UNDERSTAND_SYSTEM,
        user_message,
        TripIntent,
        purpose="understand",
    )

    assumptions = list(state.get("assumptions", []))
    warnings = list(state.get("warnings", []))

    destination = raw_intent.destination.strip() if raw_intent.destination else None
    if not destination:
        destination = None

    num_days = raw_intent.num_days if raw_intent.num_days is not None else 2
    max_days = max(1, deps.settings.ai_max_days)
    if num_days > max_days:
        num_days = max_days
        assumptions = _append_unique(
            assumptions,
            f"Trip length capped at {max_days} days.",
        )

    travelers = raw_intent.travelers if raw_intent.travelers is not None else 2
    tp = state["request"].travel_profile
    tp_pace = None
    if isinstance(tp, dict) and tp.get("pace"):
        tp_pace = "normal" if tp["pace"] == "balanced" else tp["pace"]
        if tp_pace not in {"relaxed", "normal", "packed"}:
            tp_pace = None
    tp_budget = (
        tp.get("budget_level")
        if isinstance(tp, dict) and tp.get("budget_level") in {"budget", "mid", "premium"}
        else None
    )
    tp_interests = (
        map_interests_to_categories(tp.get("interests"))
        if isinstance(tp, dict) and tp.get("interests")
        else []
    )

    budget_level = raw_intent.budget_level or tp_budget or "mid"
    pace = raw_intent.pace or tp_pace or "normal"
    interests = (
        list(raw_intent.interests)
        if raw_intent.interests
        else (tp_interests[:5] if tp_interests else ["sights", "food"])
    )
    merged_avoid = list(raw_intent.avoid)
    if isinstance(tp, dict) and isinstance(tp.get("avoid"), list):
        for hint in tp["avoid"]:
            if len(merged_avoid) >= 5:
                break
            cleaned_hint = str(hint).strip()
            if cleaned_hint and cleaned_hint not in merged_avoid:
                merged_avoid.append(cleaned_hint)

    if isinstance(tp, dict):
        summary_str = describe_travel_profile(tp)
        if summary_str:
            assumptions = [f"Planned for: {summary_str}", *[a for a in assumptions if not a.startswith("Planned for:")]]
        assumptions = _append_unique(
            assumptions,
            f"Used your travel style: {tp.get('pace', 'balanced')} pace.",
        )

    start_date = raw_intent.start_date
    if start_date is not None and start_date < today:
        start_date = None
        assumptions = _append_unique(
            assumptions,
            "Past start date removed; dates left flexible.",
        )

    normalized = TripIntent(
        destination=destination,
        num_days=num_days,
        start_date=start_date,
        travelers=travelers,
        budget_level=budget_level,
        budget_total_inr=raw_intent.budget_total_inr,
        interests=interests,
        pace=pace,
        must_include=list(raw_intent.must_include),
        avoid=merged_avoid,
        needs_clarification=raw_intent.needs_clarification,
        question=raw_intent.question,
    )

    if normalized.needs_clarification or destination is None:
        question = (
            normalized.question.strip()
            if normalized.question and normalized.question.strip()
            else "Which city would you like to visit, and for how many days?"
        )[:300]
        return {
            "intent": normalized,
            "assumptions": assumptions,
            "warnings": warnings,
            "outcome": "needs_input",
            "question": question,
        }

    return {
        "intent": normalized,
        "assumptions": assumptions,
        "warnings": warnings,
    }


async def resolve_city_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    intent = state["intent"]
    assert intent.destination is not None

    try:
        city = await deps.geoapify.geocode_city(intent.destination)
    except (GeoapifyNotConfigured, GeoapifyUnavailable) as exc:
        raise PlannerError(
            "places_unavailable",
            "Place search is busy. Please try again.",
        ) from exc

    if city is None:
        question = (
            f'I couldn\'t find "{intent.destination}". Which city or town did you mean?'
        )[:300]
        return {
            "outcome": "needs_input",
            "question": question,
        }

    return {"city": city}


async def find_places_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    await deps.report("finding_places", 35)
    intent = state["intent"]
    city = state["city"]
    req = state.get("request")
    assumptions = list(state.get("assumptions", []))

    categories_ordered = list(
        dict.fromkeys([*intent.interests, "food", "stays"])
    )[:6]

    candidates: dict[str, Candidate] = dict(state.get("candidates") or {})
    seen_place_ids: set[str] = {c.place_id for c in candidates.values()}
    accepted_places: list[tuple[str, float, float]] = [
        (" ".join(c.name.strip().lower().split()), c.lat, c.lon)
        for c in candidates.values()
    ]
    base_max = max(1, deps.settings.ai_max_candidates)
    max_candidates = max(base_max, len(candidates) + 20) if candidates else base_max
    counter = (
        max(
            (int(k[1:]) for k in candidates if k.startswith("c") and k[1:].isdigit()),
            default=0,
        )
        + 1
    )

    include_saved = bool(
        req
        and (
            req.saved_places is not None
            or wants_saved_places(req.prompt)
            or wants_saved_places(req.edit_instruction)
        )
    )
    if include_saved and req is not None:
        matched_saved = filter_saved_places_for_city(
            req.saved_places,
            city.name,
            city.lat,
            city.lon,
            max_items=20,
        )
        if not matched_saved:
            assumptions = _append_unique(
                assumptions,
                f"You have no saved places in {city.name} yet.",
            )
        else:
            valid_cats = {c.value for c in Category}
            for sp in matched_saved:
                if len(candidates) >= max_candidates:
                    break
                sp_pid = (sp.get("place_id") or f"saved:{sp['place_key']}").strip()
                norm_name = " ".join(str(sp["name"]).strip().lower().split())
                if sp_pid in seen_place_ids:
                    for existing in candidates.values():
                        if existing.place_id == sp_pid:
                            existing.saved = True
                    continue
                matched_existing_dup = False
                for existing in candidates.values():
                    ex_name = " ".join(existing.name.strip().lower().split())
                    if (
                        ex_name == norm_name
                        and _haversine_meters(existing.lat, existing.lon, float(sp["lat"]), float(sp["lon"]))
                        <= 50.0
                    ):
                        existing.saved = True
                        matched_existing_dup = True
                        break
                if matched_existing_dup:
                    continue

                raw_cat = str(sp.get("category") or "sights").lower()
                cat_val = raw_cat if raw_cat in valid_cats else "sights"
                key = f"c{counter}"
                counter += 1
                seen_place_ids.add(sp_pid)
                accepted_places.append((norm_name, float(sp["lat"]), float(sp["lon"])))
                candidates[key] = Candidate(
                    key=key,
                    place_id=sp_pid,
                    name=str(sp["name"]),
                    category=cat_val,
                    lat=float(sp["lat"]),
                    lon=float(sp["lon"]),
                    address=sp.get("address"),
                    saved=True,
                )

    try:
        for cat_name in categories_ordered:
            places, _ = await deps.geoapify.search_places(
                city.place_id,
                Category(cat_name),
                limit=15,
                offset=0,
            )
            for place in places:
                if len(candidates) >= max_candidates:
                    break
                if place.id in seen_place_ids:
                    continue

                norm_name = " ".join(place.name.strip().lower().split())
                duplicate_nearby = any(
                    existing_name == norm_name
                    and _haversine_meters(existing_lat, existing_lon, place.lat, place.lon) <= 50.0
                    for existing_name, existing_lat, existing_lon in accepted_places
                )
                if duplicate_nearby:
                    continue

                key = f"c{counter}"
                counter += 1
                seen_place_ids.add(place.id)
                accepted_places.append((norm_name, place.lat, place.lon))
                candidates[key] = Candidate(
                    key=key,
                    place_id=place.id,
                    name=place.name,
                    category=place.category.value,
                    lat=place.lat,
                    lon=place.lon,
                    address=place.address,
                )
            if len(candidates) >= max_candidates:
                break
    except (GeoapifyNotConfigured, GeoapifyUnavailable) as exc:
        raise PlannerError(
            "places_unavailable",
            "Place search is busy. Please try again.",
        ) from exc

    non_stay_count = sum(1 for c in candidates.values() if c.category != "stays")
    num_days = intent.num_days or 2
    if non_stay_count < num_days * 2:
        raise PlannerError(
            "not_enough_places",
            f"I couldn't find enough places in {city.name} on the map. Try a bigger nearby city.",
        )

    return {"candidates": candidates, "assumptions": assumptions}


async def check_weather_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    await deps.report("checking_weather", 60)
    intent = state["intent"]
    city = state["city"]
    assumptions = list(state.get("assumptions", []))
    warnings = list(state.get("warnings", []))

    num_days = intent.num_days or 2
    if intent.start_date is None:
        assumptions = _append_unique(
            assumptions,
            "Weather not checked: trip dates are not set or too far ahead.",
        )
        return {"weather": None, "assumptions": assumptions, "warnings": warnings}

    today = deps.clock()
    end_date = intent.start_date + timedelta(days=num_days - 1)
    if intent.start_date < today or end_date > today + timedelta(days=16):
        assumptions = _append_unique(
            assumptions,
            "Weather not checked: trip dates are not set or too far ahead.",
        )
        return {"weather": None, "assumptions": assumptions, "warnings": warnings}

    forecasts = await deps.weather.daily_forecast(
        city.lat,
        city.lon,
        intent.start_date,
        num_days,
    )
    if forecasts is None:
        warnings = _append_unique(
            warnings,
            "Weather forecast unavailable; pack for typical seasonal conditions.",
        )
        return {"weather": None, "assumptions": assumptions, "warnings": warnings}

    for day_idx, day_weather in enumerate(forecasts, start=1):
        if day_weather.rain_chance_pct >= 70:
            warnings = _append_unique(
                warnings,
                f"Day {day_idx}: high chance of rain — keep indoor options ready.",
            )

    return {"weather": forecasts, "assumptions": assumptions, "warnings": warnings}


async def build_days_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    repair_feedback = state.get("repair_feedback")
    if not repair_feedback:
        await deps.report("building_days", 80)

    intent = state["intent"]
    city = state["city"]
    candidates = state["candidates"]
    weather = state.get("weather")
    assumptions = list(state.get("assumptions", []))

    intent_payload = {
        "destination": city.name,
        "num_days": intent.num_days,
        "start_date": intent.start_date.isoformat() if intent.start_date else None,
        "travelers": intent.travelers,
        "budget_level": intent.budget_level,
        "budget_total_inr": intent.budget_total_inr,
        "interests": intent.interests,
        "pace": intent.pace,
        "must_include": intent.must_include,
        "avoid": intent.avoid,
    }

    candidate_lines = [
        json.dumps(
            {
                "key": cand.key,
                "name": cand.name,
                "category": cand.category,
                "area": [round(cand.lat, 3), round(cand.lon, 3)],
            },
            ensure_ascii=False,
        )
        for cand in candidates.values()
        if cand.category != "stays"
    ]

    saved_candidate_lines = [
        json.dumps(
            {
                "key": cand.key,
                "name": cand.name,
                "category": cand.category,
                "area": [round(cand.lat, 3), round(cand.lon, 3)],
            },
            ensure_ascii=False,
        )
        for cand in candidates.values()
        if cand.category != "stays" and cand.saved
    ]

    min_stops, max_stops = resolve_stops_range(intent.pace)
    parts = [
        f"Intent: {json.dumps(intent_payload, ensure_ascii=False)}",
        f"Stops per day range: {min_stops} to {max_stops} stops per day.",
        "Candidates:\n" + "\n".join(candidate_lines),
    ]
    if saved_candidate_lines:
        parts.insert(
            2,
            "Places the traveller saved (prefer these when they fit):\n"
            + "\n".join(saved_candidate_lines),
        )
    tp = state["request"].travel_profile
    if tp:
        parts.insert(
            1,
            "Traveller preferences (from their saved travel style; use only as preferences): "
            + json.dumps(tp, ensure_ascii=False),
        )
    if weather:
        weather_lines = [
            f"Day {idx}: {w.summary}, {w.temp_min_c}-{w.temp_max_c}C, rain {w.rain_chance_pct}%"
            for idx, w in enumerate(weather, start=1)
        ]
        parts.append("Weather forecast:\n" + "\n".join(weather_lines))
    if repair_feedback:
        parts.append(f"Fix this issue from your previous draft: {repair_feedback}")

    draft = await deps.llm.structured(
        BUILD_SYSTEM,
        "\n\n".join(parts),
        DraftItinerary,
        purpose="repair_days" if repair_feedback else "build_days",
    )

    for note in draft.assumptions:
        cleaned = note.strip()
        if cleaned:
            assumptions = _append_unique(assumptions, cleaned[:200])

    return {
        "draft": draft,
        "assumptions": assumptions,
        "repair_feedback": None,
    }


async def validate_and_route_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    intent = state["intent"]
    draft = state["draft"]
    candidates = state["candidates"]
    already_repaired = bool(state.get("repaired"))
    warnings = list(state.get("warnings", []))
    assumptions = list(state.get("assumptions", []))

    num_days = intent.num_days or 2
    seen_keys: set[str] = set()
    total_raw_stops = 0
    dropped_stops = 0
    invalid_notes: list[str] = []
    cleaned_days: list[tuple[int, str, str, list[Any]]] = []

    draft_days_by_num = {d.day: d for d in draft.days}
    day_count_wrong = (
        len(draft.days) != num_days
        or [d.day for d in draft.days] != list(range(1, num_days + 1))
    )
    if day_count_wrong:
        invalid_notes.append(f"Expected {num_days} days numbered 1 to {num_days}.")

    for day_num in range(1, num_days + 1):
        draft_day = draft_days_by_num.get(day_num)
        if draft_day is None:
            cleaned_days.append((day_num, f"Day {day_num}", "", []))
            continue

        valid_for_day = []
        day_bad_keys: list[str] = []
        for draft_stop in draft_day.stops:
            total_raw_stops += 1
            key = draft_stop.candidate_key
            cand = candidates.get(key)
            if cand is None or cand.category == "stays" or key in seen_keys:
                dropped_stops += 1
                day_bad_keys.append(key)
                continue
            seen_keys.add(key)
            valid_for_day.append((draft_stop, cand))

        if day_bad_keys:
            invalid_notes.append(
                f"Day {day_num} used invalid or duplicate keys: {', '.join(day_bad_keys)}."
            )
        req = state.get("request")
        is_edit_mode = bool(req and req.mode == "edit")
        min_stops_required = 1 if is_edit_mode else 2
        if len(valid_for_day) < min_stops_required:
            invalid_notes.append(
                f"Day {day_num} ended with fewer than {min_stops_required} valid non-stay stops."
            )
        _, max_stops = resolve_stops_range(intent.pace)
        if len(valid_for_day) > max_stops:
            valid_for_day = valid_for_day[:max_stops]
            warnings = _append_unique(
                warnings,
                "Trimmed extra stops to match your trip pace.",
            )
        cleaned_days.append((day_num, draft_day.title, draft_day.summary, valid_for_day))

    too_many_dropped = total_raw_stops > 0 and (dropped_stops / total_raw_stops) > 0.30
    any_day_too_short = any(
        len(day_stops) < (1 if (state.get("request") and state["request"].mode == "edit") else 2)
        for _, _, _, day_stops in cleaned_days
    )
    needs_repair = (not already_repaired) and (
        day_count_wrong or any_day_too_short or too_many_dropped
    )
    if needs_repair:
        feedback = " ".join(invalid_notes)[:400] or "Use only valid non-stay keys with 2+ stops per day."
        return {
            "repair_feedback": feedback,
            "repaired": True,
        }

    if dropped_stops > 0 or day_count_wrong:
        warnings = _append_unique(
            warnings,
            "Some suggested stops could not be verified and were skipped.",
        )

    _, max_stops_allowed = resolve_stops_range(intent.pace)
    saved_non_stay = [
        cand for cand in candidates.values() if cand.saved and cand.category != "stays"
    ]
    if saved_non_stay:
        final_used_keys = {
            draft_stop.candidate_key
            for _, _, _, valid_for_day in cleaned_days
            for draft_stop, _ in valid_for_day
        }
        used_saved = sum(1 for cand in saved_non_stay if cand.key in final_used_keys)
        days_had_room = any(
            len(valid_for_day) < max_stops_allowed
            for _, _, _, valid_for_day in cleaned_days
        )
        if used_saved < (len(saved_non_stay) / 2.0) and days_had_room:
            warnings = _append_unique(
                warnings,
                "Some of your saved places didn't fit this plan.",
            )

    stop_payloads: dict[int, list[dict[str, Any]]] = {}
    travel_minutes_by_day: dict[int, int] = {}
    day_routes: dict[int, DayRoute | None] = {}

    for day_num, _, _, valid_for_day in cleaned_days:
        valid_for_day.sort(key=lambda pair: _hhmm_to_minutes(pair[0].start_time))
        points = [(cand.lat, cand.lon) for _, cand in valid_for_day]

        durations: list[int] = []
        route_model: DayRoute | None = None
        if len(points) >= 2:
            osrm_route = await deps.osrm.route(points)
            if osrm_route is not None:
                durations = osrm_route.legs_min
                route_model = DayRoute(
                    coordinates=osrm_route.coordinates,
                    distance_km=osrm_route.distance_km,
                    duration_min=osrm_route.duration_min,
                    source="osrm",
                )
            else:
                durations = [
                    haversine_minutes(points[i - 1], points[i])
                    for i in range(1, len(points))
                ]
                warnings = _append_unique(
                    warnings,
                    "Travel times are rough estimates (routing service unavailable).",
                )
        day_routes[day_num] = route_model

        day_stop_dicts: list[dict[str, Any]] = []
        prev_end_min: int | None = None
        day_travel_sum = 0

        for order, (draft_stop, cand) in enumerate(valid_for_day, start=1):
            travel_min = None if order == 1 else durations[order - 2]
            if travel_min is not None:
                day_travel_sum += travel_min

            start_min = _hhmm_to_minutes(draft_stop.start_time)
            if prev_end_min is not None and travel_min is not None:
                earliest = prev_end_min + travel_min
                if start_min < earliest:
                    start_min = min(23 * 60 + 45, earliest)
                    assumptions = _append_unique(
                        assumptions,
                        "Adjusted some start times to allow travel time.",
                    )

            prev_end_min = start_min + draft_stop.duration_min
            day_stop_dicts.append(
                {
                    "id": f"d{day_num}s{order}",
                    "order": order,
                    "name": cand.name[:200],
                    "category": cand.category,
                    "lat": cand.lat,
                    "lon": cand.lon,
                    "start_time": _minutes_to_hhmm(start_min),
                    "duration_min": draft_stop.duration_min,
                    "travel_from_prev_min": travel_min,
                    "cost_estimate": float(draft_stop.cost_estimate_inr),
                    "cost_kind": "estimated",
                    "notes": draft_stop.notes[:500] if draft_stop.notes else None,
                    "why": sanitize_why(draft_stop.why)
                    or ("You saved this place" if cand.saved else None),
                    "place_id": (
                        None
                        if cand.place_id.startswith("cur:") or cand.place_id.startswith("saved:")
                        else cand.place_id[:600]
                    ),
                }
            )

        stop_payloads[day_num] = day_stop_dicts
        travel_minutes_by_day[day_num] = day_travel_sum

    state["stop_payloads"] = stop_payloads
    return {
        "stop_payloads": stop_payloads,
        "travel_minutes_by_day": travel_minutes_by_day,
        "day_routes": day_routes,
        "warnings": warnings,
        "assumptions": assumptions,
        "repair_feedback": None,
    }


async def budget_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    await deps.report("checking_budget", 90)
    intent = state["intent"]
    stop_payloads = state.get("stop_payloads", {})
    travel_minutes_by_day = state.get("travel_minutes_by_day", {})
    warnings = list(state.get("warnings", []))
    assumptions = list(state.get("assumptions", []))
    request = state["request"]

    num_days = intent.num_days or 2
    travelers = intent.travelers or 2
    budget_level = intent.budget_level or "mid"

    activity_cost_per_person = sum(
        float(stop.get("cost_estimate") or 0.0)
        for day_stops in stop_payloads.values()
        for stop in day_stops
    )
    travel_list = [travel_minutes_by_day.get(day_num, 0) for day_num in range(1, num_days + 1)]

    budget, over_budget_warning = compute_budget(
        num_days=num_days,
        travelers=travelers,
        budget_level=budget_level,
        activity_cost_per_person_sum=activity_cost_per_person,
        travel_minutes_by_day=travel_list,
        budget_total_inr=intent.budget_total_inr,
    )
    if over_budget_warning:
        warnings = _append_unique(warnings, over_budget_warning)

    if request.profile is not None and request.profile.currency != "INR":
        assumptions = _append_unique(assumptions, "Prices shown in INR.")

    return {
        "budget": budget,
        "warnings": warnings,
        "assumptions": assumptions,
    }


async def assemble_node(state: PlanState, deps: PlanningDeps) -> dict[str, Any]:
    intent = state["intent"]
    city = state["city"]
    draft = state["draft"]
    weather_list = state.get("weather")
    stop_payloads = state.get("stop_payloads", {})
    day_routes = state.get("day_routes", {})
    budget = state.get("budget")
    warnings = list(dict.fromkeys(state.get("warnings", [])))[:20]
    assumptions = list(dict.fromkeys(state.get("assumptions", [])))[:20]

    num_days = intent.num_days or 2
    travelers = intent.travelers or 2
    draft_days_by_num = {d.day: d for d in draft.days}
    preserved_weather = state.get("preserved_day_weather") or {}

    days: list[Day] = []
    for day_num in range(1, num_days + 1):
        draft_day = draft_days_by_num.get(day_num)
        day_date = (
            intent.start_date + timedelta(days=day_num - 1)
            if intent.start_date is not None
            else None
        )
        day_weather = (
            weather_list[day_num - 1]
            if weather_list is not None and (day_num - 1) < len(weather_list)
            else preserved_weather.get(day_num)
        )
        raw_stops = stop_payloads.get(day_num, [])
        days.append(
            Day(
                day=day_num,
                date=day_date,
                title=draft_day.title if draft_day else f"Day {day_num} in {city.name}",
                summary=draft_day.summary if draft_day else "",
                weather=day_weather,
                stops=[Stop(**item) for item in raw_stops],
                route=day_routes.get(day_num),
            )
        )

    raw_itinerary = {
        "schema_version": 1,
        "title": draft.title[:120],
        "destination": Destination(
            name=city.name[:120],
            region=None,
            country="India",
            lat=city.lat,
            lon=city.lon,
        ),
        "start_date": intent.start_date,
        "num_days": num_days,
        "travelers": travelers,
        "currency": "INR",
        "budget": budget,
        "days": days,
        "warnings": warnings,
        "assumptions": assumptions,
    }

    try:
        validated = validate_itinerary(raw_itinerary)
    except ItineraryInvalid as exc:
        logger.warning("Assembled AI itinerary failed validation: %s", exc)
        raise PlannerError(
            "invalid_plan",
            "The plan didn't come out right. Please try again.",
        ) from exc

    request = state.get("request")
    if request and request.mode == "edit" and request.current_itinerary:
        current_model = validate_itinerary(request.current_itinerary)
        validated, edit_summary = apply_edit_guards(
            request,
            current_model,
            validated,
            state.get("edit_summary"),
        )
        return {
            "itinerary": validated,
            "edit_summary": edit_summary,
            "outcome": "ready",
        }

    return {
        "itinerary": validated,
        "outcome": "ready",
    }
