from shapely.geometry import Point, Polygon
from cones import build_cone_meters, keep_visible_from_origin, parse_direction


def test_cone_direction_zero_is_north_clockwise():
    cone = build_cone_meters(0.0, 0.0, direction_deg=0.0, radius_m=25.0, fov_deg=90.0)

    # North (+y) is inside; South (-y) is outside
    assert cone.contains(Point(0.0, 15.0))
    assert not cone.contains(Point(0.0, -15.0))

    # Clockwise check: East-of-North (5, 12) is inside, West (-12, 5) is outside
    assert cone.contains(Point(5.0, 12.0))
    assert not cone.contains(Point(-12.0, 5.0))


def test_cone_direction_ninety_is_east():
    cone = build_cone_meters(0.0, 0.0, direction_deg=90.0, radius_m=25.0, fov_deg=90.0)

    assert cone.contains(Point(15.0, 0.0))
    assert not cone.contains(Point(-15.0, 0.0))


def test_camera_without_direction_is_full_circle():
    cone = build_cone_meters(0.0, 0.0, direction_deg=None, radius_m=25.0, fov_deg=90.0)

    for pt in [(0.0, 15.0), (0.0, -15.0), (15.0, 0.0), (-15.0, 0.0)]:
        assert cone.contains(Point(*pt))


def test_camera_blocked_behind_building_wall():
    origin = Point(0.0, 0.0)
    cone = build_cone_meters(0.0, 0.0, direction_deg=0.0, radius_m=25.0, fov_deg=90.0)

    # Wall directly in front of the camera (y = 8..10)
    wall = Polygon([(-20.0, 8.0), (20.0, 8.0), (20.0, 10.0), (-20.0, 10.0)])
    clipped = keep_visible_from_origin(cone.difference(wall), origin)

    assert clipped.contains(Point(0.0, 4.0))
    assert not clipped.contains(Point(0.0, 15.0))


def test_parse_direction_prefers_camera_direction_and_wraps():
    assert parse_direction({"camera:direction": "365", "direction": "90"}) == 5.0
    assert parse_direction({"direction": "106;180"}) == 106.0
    assert parse_direction({"man_made": "surveillance"}) is None
