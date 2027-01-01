import json
from pathlib import Path
import osmnx as ox
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from routing import PLACE_NAME, compute_routes, load_graph_and_cones

DATA_DIR = Path("data")
BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Surveillance Dodge Map")

G = load_graph_and_cones(PLACE_NAME)
CONES_FC = json.loads((DATA_DIR / f"{PLACE_NAME}_cones.geojson").read_text(encoding="utf-8"))
CAMS_RAW = json.loads((DATA_DIR / f"{PLACE_NAME}_cameras.json").read_text(encoding="utf-8"))

buildings_path = DATA_DIR / f"{PLACE_NAME}_buildings.geojson"
BUILDINGS_FC = (
    json.loads(buildings_path.read_text(encoding="utf-8"))
    if buildings_path.exists()
    else {"type": "FeatureCollection", "features": []}
)


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/api/cones")
def get_cones():
    return JSONResponse(CONES_FC)


@app.get("/api/buildings")
def get_buildings():
    return JSONResponse(BUILDINGS_FC)


@app.get("/api/cameras")
def get_cameras():
    features = []
    for el in CAMS_RAW.get("elements", []):
        if el.get("type") == "node" and "lat" in el and "lon" in el:
            tags = el.get("tags", {})
            features.append({
                "type": "Feature",
                "properties": {
                    "id": el.get("id"),
                    "direction": tags.get("camera:direction") or tags.get("direction"),
                    "surveillance_type": tags.get("surveillance:type", "unknown"),
                },
                "geometry": {"type": "Point", "coordinates": [el["lon"], el["lat"]]},
            })
    return JSONResponse({"type": "FeatureCollection", "features": features})


@app.get("/api/route")
def get_route(
    start_lat: float = Query(...),
    start_lon: float = Query(...),
    end_lat: float = Query(...),
    end_lon: float = Query(...),
):
    try:
        orig = ox.distance.nearest_nodes(G, X=start_lon, Y=start_lat)
        dest = ox.distance.nearest_nodes(G, X=end_lon, Y=end_lat)
        routes = compute_routes(G, orig, dest)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc

    return JSONResponse({
        "source": "openstreetmap",
        "disclaimer": "Unmapped cameras are missing; 0 mapped cameras on a route means zero mapped coverage.",
        "routes": routes,
    })
