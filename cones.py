import json
import math
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import Point, Polygon, mapping, shape
from shapely.ops import unary_union

DATA_DIR = Path("data")
PLACE_NAME = "nehru_place"


def parse_direction(tags: dict) -> float | None:
    for key in ("camera:direction", "direction"):
        val = tags.get(key)
        if val is None:
            continue
        try:
            return float(str(val).strip().split(";")[0]) % 360.0
        except ValueError:
            continue
    return None


def build_cone_meters(
    x: float,
    y: float,
    direction_deg: float | None,
    radius_m: float = 25.0,
    fov_deg: float = 90.0,
    segments: int = 24,
) -> Polygon:
    origin = Point(x, y)
    if direction_deg is None:
        return origin.buffer(radius_m, quad_segs=segments)

    half = fov_deg / 2.0
    start_bearing = direction_deg - half
    end_bearing = direction_deg + half

    coords = [(x, y)]
    for i in range(segments + 1):
        bearing = math.radians(
            start_bearing + (end_bearing - start_bearing) * (i / segments)
        )
        # 0° = North (+y), clockwise (+x = East)
        dx = radius_m * math.sin(bearing)
        dy = radius_m * math.cos(bearing)
        coords.append((x + dx, y + dy))
    coords.append((x, y))
    return Polygon(coords)


def keep_visible_from_origin(geom, origin: Point):
    if geom.is_empty:
        return geom
    parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    origin_near = origin.buffer(1e-6)
    visible = [
        p
        for p in parts
        if p.touches(origin) or p.contains(origin) or p.intersects(origin_near)
    ]
    if not visible:
        return parts[0]
    return visible[0] if len(visible) == 1 else unary_union(visible)


def _project_geom(geom, transformer: Transformer):
    if geom.geom_type == "Polygon":
        ext = [transformer.transform(x, y) for x, y in geom.exterior.coords]
        holes = [
            [transformer.transform(x, y) for x, y in ring.coords]
            for ring in geom.interiors
        ]
        return Polygon(ext, holes)
    if geom.geom_type == "MultiPolygon":
        parts = [_project_geom(g, transformer) for g in geom.geoms]
        return unary_union(parts)
    return None


def build_camera_cones(cameras_data: dict, buildings_geojson: dict) -> dict:
    building_polys = []
    for feat in buildings_geojson.get("features", []):
        geom = feat.get("geometry")
        if not geom:
            continue
        poly = shape(geom)
        if not poly.is_empty and poly.is_valid:
            building_polys.append(poly)

    # Nehru Place / Delhi is UTM Zone 43N (EPSG:32643)
    utm_epsg = "EPSG:32643"
    to_m = Transformer.from_crs("EPSG:4326", utm_epsg, always_xy=True)
    to_ll = Transformer.from_crs(utm_epsg, "EPSG:4326", always_xy=True)

    buildings_m = [
        g for g in (_project_geom(p, to_m) for p in building_polys) if g is not None
    ]
    buildings_union = unary_union(buildings_m) if buildings_m else None

    features = []
    directed_count = 0
    circle_count = 0

    for el in cameras_data.get("elements", []):
        if el.get("type") != "node":
            continue
        lat, lon = el.get("lat"), el.get("lon")
        if lat is None or lon is None:
            continue

        tags = el.get("tags", {})
        direction = parse_direction(tags)
        if direction is None:
            circle_count += 1
        else:
            directed_count += 1

        cx, cy = to_m.transform(lon, lat)
        origin_m = Point(cx, cy)
        cone = build_cone_meters(cx, cy, direction, radius_m=25.0, fov_deg=90.0)

        if buildings_union is not None and not buildings_union.is_empty:
            cone = keep_visible_from_origin(cone.difference(buildings_union), origin_m)

        if cone.is_empty:
            continue

        clipped_ll = _project_geom(cone, to_ll)
        if clipped_ll is None or clipped_ll.is_empty:
            continue

        polys = (
            list(clipped_ll.geoms)
            if clipped_ll.geom_type == "MultiPolygon"
            else [clipped_ll]
        )

        for p in polys:
            if p.is_empty:
                continue
            features.append({
                "type": "Feature",
                "properties": {
                    "id": el.get("id"),
                    "direction": direction,
                    "has_direction": direction is not None,
                    "surveillance_type": tags.get("surveillance:type", "unknown"),
                },
                "geometry": mapping(p),
            })

    print(
        f"Cones built: {directed_count} directed (90°/25m), {circle_count} circles (25m)"
    )
    return {"type": "FeatureCollection", "features": features}


if __name__ == "__main__":
    cams = json.loads(
        (DATA_DIR / f"{PLACE_NAME}_cameras.json").read_text(encoding="utf-8")
    )
    bldgs = json.loads(
        (DATA_DIR / f"{PLACE_NAME}_buildings.geojson").read_text(encoding="utf-8")
    )
    fc = build_camera_cones(cams, bldgs)
    out_path = DATA_DIR / f"{PLACE_NAME}_cones.geojson"
    out_path.write_text(json.dumps(fc), encoding="utf-8")
    print(f"Saved {len(fc['features'])} cone polygons to {out_path}")
