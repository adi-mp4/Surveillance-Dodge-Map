import json
from pathlib import Path
import osmnx as ox
import requests

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

PLACE_NAME = "nehru_place"
BBOX = (28.544, 77.245, 28.556, 77.258)  # (south, west, north, east)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "SurveillanceDodgeMap/1.0 (student project)"}


def fetch_cameras(bbox, name):
    cache = DATA_DIR / f"{name}_cameras.json"
    if cache.exists():
        print(f"Loaded cached cameras from {cache}")
        return json.loads(cache.read_text(encoding="utf-8"))

    south, west, north, east = bbox
    query = f"""
    [out:json][timeout:60];
    node["man_made"="surveillance"]({south},{west},{north},{east});
    out;
    """
    print("Fetching cameras from Overpass...")
    r = requests.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=60)
    r.raise_for_status()
    data = r.json()
    cache.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Saved {len(data.get('elements', []))} cameras to {cache}")
    return data


def fetch_streets_and_buildings(bbox, name):
    south, west, north, east = bbox
    graph_cache = DATA_DIR / f"{name}_walk.graphml"
    bldg_cache = DATA_DIR / f"{name}_buildings.geojson"

    if graph_cache.exists():
        print(f"Loaded cached streets from {graph_cache}")
        G = ox.load_graphml(graph_cache)
    else:
        print("Downloading walking streets with OSMnx...")
        G = ox.graph_from_bbox(bbox=(west, south, east, north), network_type="walk")
        ox.save_graphml(G, graph_cache)
        print(f"Saved graph: {len(G.nodes)} nodes, {len(G.edges)} edges")

    if bldg_cache.exists():
        print(f"Loaded cached buildings from {bldg_cache}")
    else:
        print("Downloading buildings with OSMnx...")
        buildings = ox.features_from_bbox(bbox=(west, south, east, north), tags={"building": True})
        buildings = buildings[buildings.geometry.type.isin(["Polygon", "MultiPolygon"])]
        buildings[["geometry"]].to_file(bldg_cache, driver="GeoJSON")
        print(f"Saved {len(buildings)} buildings to {bldg_cache}")

    return G


if __name__ == "__main__":
    cams = fetch_cameras(BBOX, PLACE_NAME)
    print("Sample tags:", [el.get("tags", {}) for el in cams["elements"][:3]])
    fetch_streets_and_buildings(BBOX, PLACE_NAME)
    print("Done fetching & caching!")
