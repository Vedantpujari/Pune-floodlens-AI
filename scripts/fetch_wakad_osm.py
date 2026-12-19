"""Fetch real OpenStreetMap road network and civic facility data for Wakad, Pimpri-Chinchwad.

Tries Overpass API first with a short timeout; if Overpass mirrors are busy/unavailable,
falls back cleanly to tiled OpenStreetMap API v0.6 `/api/0.6/map.json` requests.
Data license: OpenStreetMap contributors (ODbL).
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
]

OSM_MAP_ENDPOINT = "https://api.openstreetmap.org/api/0.6/map.json"

# Core Wakad, Pimpri-Chinchwad, Maharashtra, India
WAKAD_BBOX = {
    "south": 18.5840,
    "west": 73.7420,
    "north": 18.6140,
    "east": 73.7780,
}

ALLOWED_HIGHWAYS = {
    "motorway",
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "unclassified",
    "residential",
    "living_street",
    "service",
    "motorway_link",
    "trunk_link",
    "primary_link",
    "secondary_link",
    "tertiary_link",
}

ASSET_CATEGORY_MAP = {
    "hospital": "hospital",
    "clinic": "clinic",
    "doctors": "clinic",
    "school": "school",
    "college": "school",
    "university": "school",
    "fire_station": "fire_station",
    "police": "police",
    "community_centre": "civic_facility",
}

ROOT_DIR = Path(__file__).resolve().parents[1]
OSM_DATA_DIR = ROOT_DIR / "data" / "osm"


def haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def polyline_length_meters(coords: list[list[float]]) -> float:
    """Compute total length in meters for a list of [lng, lat] coordinates."""
    if len(coords) < 2:
        return 0.0
    return sum(
        haversine_meters(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
        for i in range(len(coords) - 1)
    )


def try_overpass(query: str) -> dict[str, Any] | None:
    headers = {
        "User-Agent": "PuneFloodLensAI/0.1 (civic-tech-prototype; Wakad PCMC)",
        "Accept": "application/json",
    }
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            with httpx.Client(timeout=20.0, headers=headers) as client:
                resp = client.post(endpoint, data={"data": query})
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            print(f"Overpass endpoint {endpoint} unavailable ({exc}); will use OSM API v0.6 tiles.")
    return None


def fetch_osm_api_tiles(bbox: dict[str, float], rows: int = 3, cols: int = 3) -> dict[str, Any]:
    """Fetch Wakad map elements in clean grid tiles via official OpenStreetMap API v0.6."""
    headers = {
        "User-Agent": "PuneFloodLensAI/0.1 (civic-tech-prototype; Wakad PCMC)",
        "Accept": "application/json",
    }
    lat_step = (bbox["north"] - bbox["south"]) / rows
    lon_step = (bbox["east"] - bbox["west"]) / cols

    nodes_by_id: dict[int, dict[str, Any]] = {}
    ways_by_id: dict[int, dict[str, Any]] = {}
    relations_by_id: dict[int, dict[str, Any]] = {}

    with httpx.Client(timeout=30.0, headers=headers) as client:
        for r_idx in range(rows):
            for c_idx in range(cols):
                s = round(bbox["south"] + r_idx * lat_step, 6)
                n = round(bbox["south"] + (r_idx + 1) * lat_step, 6)
                w = round(bbox["west"] + c_idx * lon_step, 6)
                e = round(bbox["west"] + (c_idx + 1) * lon_step, 6)
                url = f"{OSM_MAP_ENDPOINT}?bbox={w},{s},{e},{n}"
                print(f"Fetching OSM tile ({r_idx + 1},{c_idx + 1})/{rows}x{cols}: {w},{s},{e},{n}")
                resp = client.get(url)
                resp.raise_for_status()
                tile_data = resp.json()
                for elem in tile_data.get("elements", []):
                    etype = elem.get("type")
                    eid = elem.get("id")
                    if etype == "node":
                        nodes_by_id[eid] = elem
                    elif etype == "way":
                        ways_by_id[eid] = elem
                    elif etype == "relation":
                        relations_by_id[eid] = elem
                time.sleep(0.3)

    return {
        "nodes": nodes_by_id,
        "ways": ways_by_id,
        "relations": relations_by_id,
    }


def extract_from_osm_tiles(
    tiled: dict[str, Any], fetched_at: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    nodes: dict[int, dict[str, Any]] = tiled["nodes"]
    ways: dict[int, dict[str, Any]] = tiled["ways"]

    road_features: list[dict[str, Any]] = []
    asset_features: list[dict[str, Any]] = []
    seen_assets: set[tuple[str, int]] = set()

    for way_id, way in ways.items():
        tags = way.get("tags") or {}
        node_ids = way.get("nodes") or []
        coords: list[list[float]] = []
        for nid in node_ids:
            nd = nodes.get(nid)
            if nd and "lon" in nd and "lat" in nd:
                coords.append([round(float(nd["lon"]), 7), round(float(nd["lat"]), 7)])

        highway_type = tags.get("highway")
        if highway_type in ALLOWED_HIGHWAYS and len(coords) >= 2:
            lanes_raw = tags.get("lanes")
            try:
                lanes = int(str(lanes_raw).split(";")[0].strip()) if lanes_raw else None
            except ValueError:
                lanes = None

            road_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": coords},
                    "properties": {
                        "osm_way_id": way_id,
                        "name": tags.get("name") or tags.get("name:en"),
                        "highway_type": highway_type,
                        "surface": tags.get("surface"),
                        "lanes": lanes,
                        "oneway": str(tags.get("oneway", "")).lower() in {"yes", "true", "1"},
                        "maxspeed": tags.get("maxspeed"),
                        "length_meters": round(polyline_length_meters(coords), 2),
                        "data_source": "OpenStreetMap API v0.6",
                        "source_updated_at": fetched_at,
                        "raw_tags": tags,
                    },
                }
            )

        amenity = tags.get("amenity")
        name = tags.get("name") or tags.get("name:en")
        if amenity in ASSET_CATEGORY_MAP and name and len(coords) >= 1:
            key = ("way", way_id)
            if key not in seen_assets:
                seen_assets.add(key)
                avg_lng = round(sum(c[0] for c in coords) / len(coords), 7)
                avg_lat = round(sum(c[1] for c in coords) / len(coords), 7)
                asset_features.append(
                    _make_asset_feature("way", way_id, avg_lng, avg_lat, name, amenity, tags, fetched_at, "OpenStreetMap API v0.6")
                )

    for node_id, node in nodes.items():
        tags = node.get("tags") or {}
        amenity = tags.get("amenity")
        name = tags.get("name") or tags.get("name:en")
        if amenity in ASSET_CATEGORY_MAP and name and "lat" in node and "lon" in node:
            key = ("node", node_id)
            if key not in seen_assets:
                seen_assets.add(key)
                asset_features.append(
                    _make_asset_feature(
                        "node",
                        node_id,
                        round(float(node["lon"]), 7),
                        round(float(node["lat"]), 7),
                        name,
                        amenity,
                        tags,
                        fetched_at,
                        "OpenStreetMap API v0.6",
                    )
                )

    roads_fc = {
        "type": "FeatureCollection",
        "metadata": {
            "source": "OpenStreetMap API v0.6",
            "license": "Open Database License (ODbL) - (c) OpenStreetMap contributors",
            "bbox": WAKAD_BBOX,
            "fetched_at": fetched_at,
            "feature_count": len(road_features),
        },
        "features": road_features,
    }
    assets_fc = {
        "type": "FeatureCollection",
        "metadata": {
            "source": "OpenStreetMap API v0.6",
            "license": "Open Database License (ODbL) - (c) OpenStreetMap contributors",
            "bbox": WAKAD_BBOX,
            "fetched_at": fetched_at,
            "feature_count": len(asset_features),
        },
        "features": asset_features,
    }
    return roads_fc, assets_fc


def _make_asset_feature(
    osm_type: str,
    osm_id: int,
    lng: float,
    lat: float,
    name: str,
    amenity: str,
    tags: dict[str, Any],
    fetched_at: str,
    source_name: str,
) -> dict[str, Any]:
    addr_parts = [
        tags.get("addr:housename"),
        tags.get("addr:street"),
        tags.get("addr:suburb"),
        tags.get("addr:city"),
    ]
    address = ", ".join([p for p in addr_parts if p]) or None
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lng, lat]},
        "properties": {
            "osm_id": osm_id,
            "osm_type": osm_type,
            "name": name,
            "category": ASSET_CATEGORY_MAP.get(amenity, "civic_facility"),
            "amenity": amenity,
            "address": address,
            "data_source": source_name,
            "source_updated_at": fetched_at,
            "raw_tags": tags,
        },
    }


def main() -> None:
    OSM_DATA_DIR.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat()

    b = f"{WAKAD_BBOX['south']},{WAKAD_BBOX['west']},{WAKAD_BBOX['north']},{WAKAD_BBOX['east']}"
    overpass_roads = try_overpass(f'[out:json][timeout:20];way["highway"]({b});out geom;')
    overpass_assets = None
    if overpass_roads is not None:
        overpass_assets = try_overpass(
            f'[out:json][timeout:20];(nwr["amenity"="hospital"]({b});nwr["amenity"="clinic"]({b});nwr["amenity"="school"]({b});nwr["amenity"="fire_station"]({b});nwr["amenity"="police"]({b}););out center tags;'
        )

    if overpass_roads is not None and overpass_assets is not None:
        tiled_equiv: dict[str, Any] = {"nodes": {}, "ways": {}, "relations": {}}
        for el in overpass_roads.get("elements", []):
            if el.get("type") == "way" and el.get("geometry"):
                fake_nodes = []
                for idx, pt in enumerate(el["geometry"]):
                    nid = el["id"] * 10000 + idx
                    tiled_equiv["nodes"][nid] = {"id": nid, "lat": pt["lat"], "lon": pt["lon"]}
                    fake_nodes.append(nid)
                tiled_equiv["ways"][el["id"]] = {
                    "id": el["id"],
                    "nodes": fake_nodes,
                    "tags": el.get("tags", {}),
                }
        for el in overpass_assets.get("elements", []):
            if el.get("type") == "node":
                tiled_equiv["nodes"][el["id"]] = el
            elif el.get("type") == "way" and el.get("center"):
                nid = el["id"] * 10000
                tiled_equiv["nodes"][nid] = {"id": nid, "lat": el["center"]["lat"], "lon": el["center"]["lon"]}
                tiled_equiv["ways"][el["id"]] = {
                    "id": el["id"],
                    "nodes": [nid],
                    "tags": el.get("tags", {}),
                }
        roads_geojson, assets_geojson = extract_from_osm_tiles(tiled_equiv, fetched_at)
        source_used = "OpenStreetMap Overpass API"
    else:
        tiled = fetch_osm_api_tiles(WAKAD_BBOX, rows=3, cols=3)
        roads_geojson, assets_geojson = extract_from_osm_tiles(tiled, fetched_at)
        source_used = "OpenStreetMap API v0.6"

    roads_path = OSM_DATA_DIR / "wakad_roads.geojson"
    assets_path = OSM_DATA_DIR / "wakad_assets.geojson"
    meta_path = OSM_DATA_DIR / "metadata.json"

    roads_path.write_text(json.dumps(roads_geojson, indent=2), encoding="utf-8")
    assets_path.write_text(json.dumps(assets_geojson, indent=2), encoding="utf-8")
    meta_path.write_text(
        json.dumps(
            {
                "source": source_used,
                "license": "Open Database License (ODbL) - (c) OpenStreetMap contributors",
                "area": "Wakad, Pimpri-Chinchwad, Maharashtra, India",
                "bbox": WAKAD_BBOX,
                "fetched_at": fetched_at,
                "road_segments_count": roads_geojson["metadata"]["feature_count"],
                "assets_count": assets_geojson["metadata"]["feature_count"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"Saved {roads_geojson['metadata']['feature_count']} road segments to {roads_path} "
        f"and {assets_geojson['metadata']['feature_count']} civic assets to {assets_path} via {source_used}."
    )


if __name__ == "__main__":
    main()
