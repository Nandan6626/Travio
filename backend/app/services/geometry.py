import math
from collections.abc import Sequence


def round_coords(
    coords: Sequence[Sequence[float]],
    places: int = 5,
) -> list[list[float]]:
    """Round [lon, lat] coordinate pairs to `places` decimal places."""
    return [[round(float(pt[0]), places), round(float(pt[1]), places)] for pt in coords]


def _perpendicular_distance(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    x, y = point
    x1, y1 = start
    x2, y2 = end
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(x - x1, y - y1)
    num = abs(dy * x - dx * y + x2 * y1 - y2 * x1)
    den = math.hypot(dx, dy)
    return num / den


def _douglas_peucker(
    points: list[tuple[float, float]],
    tolerance: float,
) -> list[tuple[float, float]]:
    if len(points) <= 2:
        return points

    keep = [False] * len(points)
    keep[0] = True
    keep[-1] = True
    stack: list[tuple[int, int]] = [(0, len(points) - 1)]

    while stack:
        start_idx, end_idx = stack.pop()
        if end_idx - start_idx <= 1:
            continue
        max_dist = -1.0
        max_idx = -1
        for idx in range(start_idx + 1, end_idx):
            dist = _perpendicular_distance(points[idx], points[start_idx], points[end_idx])
            if dist > max_dist:
                max_dist = dist
                max_idx = idx
        if max_idx != -1 and max_dist > tolerance:
            keep[max_idx] = True
            stack.append((start_idx, max_idx))
            stack.append((max_idx, end_idx))

    return [pt for idx, pt in enumerate(points) if keep[idx]]


def simplify(
    coords: Sequence[Sequence[float]],
    tolerance_deg: float = 0.00005,
) -> list[list[float]]:
    """Simplify a [lon, lat] polyline using Douglas-Peucker while preserving endpoints."""
    pts = [(float(pt[0]), float(pt[1])) for pt in coords]
    if len(pts) <= 2:
        return [[p[0], p[1]] for p in pts]
    simplified = _douglas_peucker(pts, max(0.0, tolerance_deg))
    return [[p[0], p[1]] for p in simplified]


def cap_points(
    coords: Sequence[Sequence[float]],
    max_points: int = 500,
    initial_tolerance: float = 0.00005,
) -> list[list[float]]:
    """Reduce a coordinate list to at most `max_points` by increasing simplification."""
    current = [[float(pt[0]), float(pt[1])] for pt in coords]
    if len(current) <= max_points or max_points < 2:
        return current

    tolerance = max(1e-6, initial_tolerance)
    for _ in range(20):
        if len(current) <= max_points:
            break
        tolerance *= 2.0
        current = simplify(current, tolerance_deg=tolerance)

    if len(current) > max_points:
        step = (len(current) - 1) / (max_points - 1)
        sampled = [current[round(i * step)] for i in range(max_points - 1)]
        sampled.append(current[-1])
        return sampled

    return current
