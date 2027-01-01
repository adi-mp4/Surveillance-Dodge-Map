# Surveillance-Dodge-Map

## 🗺️ Privacy-Aware Surveillance Routing Map

A lightweight, interactive geospatial routing utility built in **Python** using **FastAPI**, **OSMnx**, and **MapLibre GL JS**. Designed for **Nehru Place, Delhi**, it maps OpenStreetMap surveillance cameras, models building-clipped field-of-view cones in local UTM projection, and calculates camera-avoiding walking routes in real time.

---

## 🛠️ Tech Stack & Prerequisites

* **Language:** Python 3.x
* **Backend Framework:** FastAPI & Uvicorn (`app.py`)
* **Geospatial & Routing:** OSMnx, NetworkX, Shapely, PyProj, & Scikit-Learn (`fetch.py`, `cones.py`, `routing.py`)
* **Frontend & Mapping:** MapLibre GL JS & OpenStreetMap Standard Raster Tiles (`index.html`)
* **Data Source:** OpenStreetMap via Overpass API
* **Target Area:** Nehru Place, Delhi (`28.544, 77.245, 28.556, 77.258`)

---

## 📐 Architecture & Workflow

1. **Data Fetching (`fetch.py`):** Queries OpenStreetMap for the Nehru Place walking street graph, building footprints, and tagged surveillance camera nodes, caching them locally inside `data/`.
2. **View Cone Generation (`cones.py`):** Projects coordinates to local UTM (`EPSG:32643`) to generate 25 m radius, 90° view cones (or full 360° circles for unmapped directions), clips sightlines against building walls, and filters out shadow artifacts.
3. **Penalized Graph Routing (`routing.py`):** Snaps user clicks to the nearest graph nodes via `scikit-learn` and runs Dijkstra's algorithm twice—comparing the standard shortest path (**red**) against a privacy-weighted path (**blue**) that applies a 150 m penalty per camera cone intersection.
4. **Interactive Web UI (`app.py` & `index.html`):** Serves cached GeoJSON layers and live `/api/route` calculations to a MapLibre frontend featuring green start/end pins, dark-themed camera hover popups, and a live distance/camera-count HUD.

---

## 🚀 Setup & Usage

1. **Install dependencies:**
   ```bash
   pip install fastapi uvicorn osmnx networkx shapely pyproj requests scikit-learn pytest
2. **Running fetch**
    ```bash
     python fetch.py
3. **Generate Cones**
    ```bash
    python cones.py
4. **Start the Server**
   ```bash
   uvicorn app:app --reload
   

