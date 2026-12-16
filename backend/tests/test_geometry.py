from app.services.geometry import cap_points, round_coords, simplify


def test_round_coords_to_five_decimals():
    coords = [[76.655212345, 12.305298765], [76.663711111, 12.302244444]]
    assert round_coords(coords, places=5) == [[76.65521, 12.3053], [76.66371, 12.30224]]


def test_simplify_collinear_straight_line_reduces_to_two_points():
    line = [[76.0 + i * 0.001, 12.0 + i * 0.001] for i in range(100)]
    simplified = simplify(line, tolerance_deg=0.00005)
    assert len(simplified) == 2
    assert simplified[0] == line[0]
    assert simplified[-1] == line[-1]


def test_simplify_keeps_l_shape_corner():
    pts = [
        [76.0, 12.0],
        [76.05, 12.0],
        [76.1, 12.0],
        [76.1, 12.05],
        [76.1, 12.1],
    ]
    simplified = simplify(pts, tolerance_deg=0.00005)
    assert [76.1, 12.0] in simplified
    assert simplified[0] == pts[0]
    assert simplified[-1] == pts[-1]


def test_cap_points_bounds_complex_polyline_to_500():
    # Zig-zag wave of 1200 points that exceeds 500 even at base tolerance
    wave = [
        [76.0 + i * 0.0005, 12.0 + (0.002 if i % 2 == 0 else -0.002)]
        for i in range(1200)
    ]
    capped = cap_points(wave, max_points=500, initial_tolerance=0.00005)
    assert len(capped) <= 500
    assert capped[0] == wave[0]
    assert capped[-1] == wave[-1]
