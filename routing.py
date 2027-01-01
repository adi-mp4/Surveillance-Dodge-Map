import json
from pathlib import Path
import networkx as nx
import osmnx as ox
from pyproj import Transformer
from shapely.geometry import LineString, shape
from shapely.strtree import STRtree

DATA_DIR = Path("data")
PLACE_NAME = "nehru_place"
CAMERA_PENALTY_M = 150.0


def load_graph_and_cones(place_name: str = PLACE_NAME):
    G = ox.load_graphml(DATA_DIR / f"{place_name}_walk.graphml")
    cones_fc = json.loads((DATA_DIR / f"{place_name}_cones.geojson").read_text(encoding="utf-8"))

    utm_epsg = "EPSG:32643"
    to_m = Transformer.from_crs("EPSG:4326", utm_epsg, always_xy=True)

    cone_polys = []
    for feat in cones_fc.get("features", []):
        geom = feat.get("geometry")
        if not geom:
            continue
        poly = shape(geom)
        coords_m = [to_m.transform(x, y) for x, y in poly.exterior.coords]
        cone_polys.append(shape({"type": "Polygon", "coordinates": [coords_m]}))

    tree = STRtree(cone_polys) if cone_polys else None

    for u, v, k, data in G.edges(keys=True, data=True):
        length = float(data.get("length", 1.0))
        if "geometry" in data:
            line_ll = data["geometry"]
        else:
            line_ll = LineString([
                (G.nodes[u]["x"], G.nodes[u]["y"]),
                (G.nodes[v]["x"], G.nodes[v]["y"]),
            ])
        line_m = LineString([to_m.transform(x, y) for x, y in line_ll.coords])

        cam_hits = 0
        if tree is not None:
            for idx in tree.query(line_m):
                if cone_polys[idx].intersects(line_m):
                    cam_hits += 1

        data["length_m"] = length
        data["camera_hits"] = cam_hits
        data["private_weight"] = length + cam_hits * CAMERA_PENALTY_M

    return G


def compute_routes(G, orig_node, dest_node):
    try:
        short_nodes = nx.shortest_path(G, orig_node, dest_node, weight="length_m")
        priv_nodes = nx.shortest_path(G, orig_node, dest_node, weight="private_weight")
    except nx.NetworkXNoPath as exc:
        raise ValueError("No walkable path between those two points in the cached graph.") from exc

    def summarize(nodes, weight_key):
        total_len = 0.0
        total_cams = 0
        coords = []
        for a, b in zip(nodes[:-1], nodes[1:]):
            edge_data = min(G[a][b].values(), key=lambda d: d.get(weight_key, 1e9))
            total_len += float(edge_data.get("length_m", 0.0))
            total_cams += int(edge_data.get("camera_hits", 0))
            coords.append([G.nodes[a]["x"], G.nodes[a]["y"]])
        coords.append([G.nodes[nodes[-1]]["x"], G.nodes[nodes[-1]]["y"]])
        return {
            "nodes": nodes,
            "coords": coords,
            "length_m": round(total_len, 1),
            "camera_hits": total_cams,
        }

    return {
        "shortest": summarize(short_nodes, "length_m"),
        "private": summarize(priv_nodes, "private_weight"),
    }
