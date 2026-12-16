from copy import deepcopy
import pytest

from app.schemas.itinerary import ITINERARY_JSON_SCHEMA, ItineraryInvalid, validate_itinerary


def _valid_payload() -> dict:
    return {
        "schema_version": 1,
        "title": "2-day trip to Mysuru",
        "destination": {
            "name": "Mysuru",
            "region": "Karnataka",
            "country": "India",
            "lat": 12.2958,
            "lon": 76.6394,
        },
        "start_date": "2026-11-10",
        "num_days": 2,
        "travelers": 2,
        "currency": "INR",
        "budget": {
            "total_estimate": 9200.0,
            "per_person": 4600.0,
            "breakdown": {
                "stay": 5000.0,
                "food": 1800.0,
                "transport": 1200.0,
                "activities": 800.0,
                "other": 400.0,
            },
            "note": "Estimated mid-range costs in INR.",
        },
        "days": [
            {
                "day": 1,
                "date": "2026-11-10",
                "title": "Day 1 in Mysuru",
                "summary": "Palace and local food.",
                "weather": {
                    "summary": "Warm and pleasant",
                    "temp_min_c": 19.0,
                    "temp_max_c": 29.0,
                    "rain_chance_pct": 15.0,
                    "source": "estimate",
                },
                "stops": [
                    {
                        "id": "d1s1",
                        "order": 1,
                        "name": "Mysore Palace",
                        "category": "sights",
                        "lat": 12.3052,
                        "lon": 76.6552,
                        "start_time": "09:00",
                        "duration_min": 120,
                        "travel_from_prev_min": None,
                        "cost_estimate": 200.0,
                        "cost_kind": "estimated",
                        "notes": "Morning visit.",
                        "place_id": None,
                    },
                    {
                        "id": "d1s2",
                        "order": 2,
                        "name": "Mylari Dosa",
                        "category": "food",
                        "lat": 12.3023,
                        "lon": 76.6634,
                        "start_time": "12:00",
                        "duration_min": 60,
                        "travel_from_prev_min": 15,
                        "cost_estimate": 300.0,
                        "cost_kind": "estimated",
                        "notes": "Classic lunch.",
                        "place_id": None,
                    },
                ],
            },
            {
                "day": 2,
                "date": "2026-11-11",
                "title": "Day 2 in Mysuru",
                "summary": "Hills and gardens.",
                "weather": None,
                "stops": [
                    {
                        "id": "d2s1",
                        "order": 1,
                        "name": "Chamundi Hill",
                        "category": "temples",
                        "lat": 12.2724,
                        "lon": 76.6708,
                        "start_time": "08:30",
                        "duration_min": 90,
                        "travel_from_prev_min": None,
                        "cost_estimate": 100.0,
                        "cost_kind": "estimated",
                        "notes": "Early climb.",
                        "place_id": None,
                    }
                ],
            },
        ],
        "warnings": [],
        "assumptions": ["Sample data."],
    }


def test_valid_itinerary_passes():
    itinerary = validate_itinerary(_valid_payload())
    assert itinerary.schema_version == 1
    assert itinerary.num_days == 2
    assert itinerary.days[0].stops[0].name == "Mysore Palace"


def test_json_schema_exported():
    assert "properties" in ITINERARY_JSON_SCHEMA
    assert "days" in ITINERARY_JSON_SCHEMA["properties"]


def test_bad_day_sequence_fails():
    payload = deepcopy(_valid_payload())
    payload["days"][1]["day"] = 3
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_mismatched_num_days_fails():
    payload = deepcopy(_valid_payload())
    payload["num_days"] = 3
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_bad_stop_order_sequence_fails():
    payload = deepcopy(_valid_payload())
    payload["days"][0]["stops"][1]["order"] = 3
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_duplicate_stop_ids_across_days_fail():
    payload = deepcopy(_valid_payload())
    payload["days"][1]["stops"][0]["id"] = "d1s1"
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_zero_zero_coordinates_fail():
    payload = deepcopy(_valid_payload())
    payload["days"][0]["stops"][0]["lat"] = 0.0
    payload["days"][0]["stops"][0]["lon"] = 0.0
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_bad_start_time_fails():
    payload = deepcopy(_valid_payload())
    payload["days"][0]["stops"][0]["start_time"] = "25:00"
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_extra_field_forbidden():
    payload = deepcopy(_valid_payload())
    payload["unexpected"] = "nope"
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(payload)


def test_day_route_validation():
    # Old payload without route stays valid and defaults route=None
    old_itinerary = validate_itinerary(_valid_payload())
    assert old_itinerary.days[0].route is None
    assert old_itinerary.days[1].route is None  # 1-stop day allowed route=None

    # Valid OSRM route
    with_route = deepcopy(_valid_payload())
    with_route["days"][0]["route"] = {
        "coordinates": [[76.6552, 12.3052], [76.6600, 12.3040], [76.6634, 12.3023]],
        "distance_km": 2.4,
        "duration_min": 9,
        "source": "osrm",
    }
    parsed = validate_itinerary(with_route)
    assert parsed.days[0].route is not None
    assert parsed.days[0].route.source == "osrm"

    # 1-point route fails
    one_point = deepcopy(_valid_payload())
    one_point["days"][0]["route"] = {
        "coordinates": [[76.6552, 12.3052]],
        "source": "estimate",
    }
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(one_point)

    # Out-of-range [200, 10] fails
    bad_coord = deepcopy(_valid_payload())
    bad_coord["days"][0]["route"] = {
        "coordinates": [[76.6552, 12.3052], [200.0, 10.0]],
        "source": "osrm",
    }
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(bad_coord)

    # 501 points fail
    too_many = deepcopy(_valid_payload())
    too_many["days"][0]["route"] = {
        "coordinates": [[76.65 + i * 0.0001, 12.30] for i in range(501)],
        "source": "osrm",
    }
    with pytest.raises(ItineraryInvalid):
        validate_itinerary(too_many)
