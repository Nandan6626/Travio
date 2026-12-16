from app.models.trip import TripDay, TripItem
from app.services.osrm import OsrmClient, haversine_km, haversine_minutes


async def recompute_day(
    day: TripDay,
    items: list[TripItem],
    osrm: OsrmClient | None,
    *,
    allow_osrm: bool = True,
) -> None:
    """Recompute travel_from_prev_min on ordered items and route JSON on the day."""
    if not items:
        day.route = None
        return

    if len(items) == 1:
        items[0].travel_from_prev_min = None
        day.route = None
        return

    points = [(item.lat, item.lon) for item in items]
    osrm_route = await osrm.route(points) if (allow_osrm and osrm is not None) else None

    if osrm_route is not None and len(osrm_route.legs_min) == len(items) - 1:
        durations = list(osrm_route.legs_min)
        day.route = {
            "coordinates": osrm_route.coordinates,
            "distance_km": osrm_route.distance_km,
            "duration_min": osrm_route.duration_min,
            "source": "osrm",
        }
    else:
        durations = [
            haversine_minutes(points[idx - 1], points[idx])
            for idx in range(1, len(points))
        ]
        total_km = sum(
            haversine_km(points[idx - 1], points[idx])
            for idx in range(1, len(points))
        )
        day.route = {
            "coordinates": [[round(p[1], 5), round(p[0], 5)] for p in points],
            "distance_km": round(total_km * 1.3, 1),
            "duration_min": sum(durations),
            "source": "estimate",
        }

    items[0].travel_from_prev_min = None
    for idx in range(1, len(items)):
        items[idx].travel_from_prev_min = durations[idx - 1]
