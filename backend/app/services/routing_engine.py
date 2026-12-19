"""Configurable NetworkX road-network routing engine for Wakad impact & detour analysis.

Never guarantees emergency route safety from incomplete or stale field observations.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.models.incident import Incident
from app.models.road_segment import RoadSegment

_GRAPH_CACHE: dict[str, Any] = {
    "signature": None,
    "main_graph": None,
    "node_coords": None,
    "largest_cc": None,
}

SAFETY_DISCLAIMER = (
    "Route analysis reflects only available observations and OpenStreetMap road topology. "
    "Never rely solely on this prototype to guarantee emergency route safety when observations "
    "are incomplete, unverified, or stale."
)

HIGHWAY_SPEED_KMPH = {
    "motorway": 55.0,
    "trunk": 45.0,
    "primary": 38.0,
    "secondary": 32.0,
    "tertiary": 26.0,
    "unclassified": 22.0,
    "residential": 20.0,
    "living_street": 15.0,
    "service": 15.0,
}


@dataclass
class RouteOption:
    strategy: str
    label: str
    passable: bool
    distance_meters: float
    estimated_minutes: float
    warnings: list[str]
    road_names: list[str]
    coordinates: list[list[float]]


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _coord_key(lng: float, lat: float) -> tuple[float, float]:
    return (round(lng, 5), round(lat, 5))


def _get_cached_main_graph(
    roads: list[RoadSegment],
) -> tuple[nx.DiGraph, dict[tuple[float, float], tuple[float, float]], set]:
    """Build or reuse the static largest-component Wakad OSM road topology graph."""
    sig = (len(roads), str(roads[0].id) if roads else "")
    if _GRAPH_CACHE["signature"] == sig and _GRAPH_CACHE["main_graph"] is not None:
        return (
            _GRAPH_CACHE["main_graph"],
            _GRAPH_CACHE["node_coords"],
            _GRAPH_CACHE["largest_cc"],
        )

    g = nx.DiGraph()
    node_coords: dict[tuple[float, float], tuple[float, float]] = {}
    for seg in roads:
        coords = seg.geojson_coords
        if len(coords) < 2:
            continue
        speed_kmph = HIGHWAY_SPEED_KMPH.get(seg.highway_type, 22.0)
        rid = str(seg.id)
        rname = seg.name or f"{seg.highway_type} road"
        for i in range(len(coords) - 1):
            lng1, lat1 = coords[i][0], coords[i][1]
            lng2, lat2 = coords[i + 1][0], coords[i + 1][1]
            u = _coord_key(lng1, lat1)
            v = _coord_key(lng2, lat2)
            if u == v:
                continue
            node_coords[u] = (lng1, lat1)
            node_coords[v] = (lng2, lat2)

            edge_len = max(1.0, _haversine_meters(lat1, lng1, lat2, lng2))
            attrs = {
                "road_id": rid,
                "name": rname,
                "highway_type": seg.highway_type,
                "length_meters": edge_len,
                "speed_kmph": speed_kmph,
            }
            g.add_edge(u, v, **attrs)
            if not seg.oneway:
                g.add_edge(v, u, **attrs)

    largest_cc = max(nx.weakly_connected_components(g), key=len) if g.number_of_nodes() > 0 else set()
    main_graph = g.subgraph(largest_cc).copy() if largest_cc else g
    _GRAPH_CACHE["signature"] = sig
    _GRAPH_CACHE["main_graph"] = main_graph
    _GRAPH_CACHE["node_coords"] = node_coords
    _GRAPH_CACHE["largest_cc"] = largest_cc
    return main_graph, node_coords, largest_cc


def _nearest_graph_node(
    lat: float,
    lng: float,
    component_nodes: set[tuple[float, float]],
    node_coords: dict[tuple[float, float], tuple[float, float]],
) -> tuple[float, float]:
    """Fast equirectangular squared-distance node snapping (exact over local city scale)."""
    cos_lat = 0.9478  # cos(18.6 deg) for Wakad
    best_node = None
    best_d2 = float("inf")
    for n in component_nodes:
        nlng, nlat = node_coords[n]
        dlat = lat - nlat
        dlng = (lng - nlng) * cos_lat
        d2 = dlat * dlat + dlng * dlng
        if d2 < best_d2:
            best_d2 = d2
            best_node = n
    assert best_node is not None
    return best_node


def _extract_route_details(
    graph: nx.DiGraph,
    node_path: list[tuple[float, float]],
    node_coords: dict[tuple[float, float], tuple[float, float]],
    road_acc_by_id: dict[str, str],
    inc_by_road: dict[str, list[str]],
    strategy: str,
    label: str,
) -> RouteOption:
    total_dist = 0.0
    total_minutes = 0.0
    warnings: list[str] = []
    seen_warnings: set[str] = set()
    road_names: list[str] = []
    coords: list[list[float]] = []

    for idx, node in enumerate(node_path):
        nlng, nlat = node_coords[node]
        coords.append([nlng, nlat])
        if idx == len(node_path) - 1:
            continue
        edge = graph[node][node_path[idx + 1]]
        dist = float(edge["length_meters"])
        speed_mps = (float(edge["speed_kmph"]) * 1000.0) / 3600.0
        total_dist += dist
        total_minutes += (dist / speed_mps) / 60.0

        rname = edge["name"]
        if not road_names or road_names[-1] != rname:
            road_names.append(rname)

        rid = edge["road_id"]
        acc = road_acc_by_id.get(rid, "UNKNOWN")
        if acc in {"CLOSED", "RESTRICTED", "CAUTION"}:
            w = f"{acc} segment on {rname}"
            if w not in seen_warnings:
                seen_warnings.add(w)
                warnings.append(w)
        hazards = inc_by_road.get(rid)
        if hazards:
            w = f"Reported waterlogging near {rname} ({', '.join(hazards)})"
            if w not in seen_warnings:
                seen_warnings.add(w)
                warnings.append(w)

    return RouteOption(
        strategy=strategy,
        label=label,
        passable=not any(w.startswith("CLOSED") for w in warnings),
        distance_meters=round(total_dist, 1),
        estimated_minutes=round(total_minutes, 1),
        warnings=warnings,
        road_names=road_names,
        coordinates=coords,
    )


def analyze_wakad_routes(
    db: Session,
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    avoid_reported_hazards: bool = True,
) -> dict[str, Any]:
    """Compute hazard-aware primary route, shortest baseline, and alternative detour."""
    roads = db.scalars(
        select(RoadSegment).options(
            load_only(
                RoadSegment.id,
                RoadSegment.name,
                RoadSegment.highway_type,
                RoadSegment.oneway,
                RoadSegment.geojson_coords,
                RoadSegment.accessibility_status,
            )
        )
    ).all()
    incidents = db.scalars(
        select(Incident)
        .options(
            load_only(
                Incident.road_segment_id,
                Incident.incident_code,
                Incident.latitude,
                Incident.longitude,
            )
        )
        .where(Incident.verification_status.in_(["VERIFIED", "UNVERIFIED"]))
    ).all()

    main_graph, node_coords, largest_cc = _get_cached_main_graph(roads)
    if main_graph.number_of_nodes() == 0:
        raise RuntimeError("Road network graph is empty. Import Wakad OSM roads first.")

    road_acc_by_id: dict[str, str] = {}
    closed_road_ids: set[str] = set()
    for seg in roads:
        rid = str(seg.id)
        road_acc_by_id[rid] = seg.accessibility_status
        if seg.accessibility_status == "CLOSED":
            closed_road_ids.add(rid)

    inc_by_road: dict[str, list[str]] = {}
    for inc in incidents:
        if inc.road_segment_id is not None:
            inc_by_road.setdefault(str(inc.road_segment_id), []).append(inc.incident_code)

    if closed_road_ids:
        closed_edges = [
            (u, v) for u, v, d in main_graph.edges(data=True) if d["road_id"] in closed_road_ids
        ]
        safe_graph = main_graph.copy()
        safe_graph.remove_edges_from(closed_edges)
        if safe_graph.number_of_nodes() == 0:
            safe_graph = main_graph
        safe_cc = max(nx.weakly_connected_components(safe_graph), key=len)
        closed_segments_excluded = len(closed_edges) // 2
    else:
        safe_graph = main_graph
        safe_cc = largest_cc
        closed_segments_excluded = 0

    origin_node = _nearest_graph_node(origin_lat, origin_lng, safe_cc, node_coords)
    dest_node = _nearest_graph_node(dest_lat, dest_lng, safe_cc, node_coords)

    def hazard_weight(_u, _v, d):
        w = float(d["length_meters"])
        rid = d["road_id"]
        acc = road_acc_by_id.get(rid, "UNKNOWN")
        if acc == "RESTRICTED":
            w *= 6.0
        elif acc == "CAUTION":
            w *= 2.5
        if avoid_reported_hazards and rid in inc_by_road:
            w *= 3.0
        return w

    routes: list[RouteOption] = []
    primary_edges: set[tuple] = set()

    try:
        path_primary = nx.shortest_path(safe_graph, origin_node, dest_node, weight=hazard_weight)
        routes.append(
            _extract_route_details(
                safe_graph,
                path_primary,
                node_coords,
                road_acc_by_id,
                inc_by_road,
                "HAZARD_AWARE_PRIMARY",
                "Hazard-Aware Recommended Route (Avoids Confirmed Closures)",
            )
        )
        primary_edges = set(zip(path_primary[:-1], path_primary[1:]))
    except nx.NetworkXNoPath:
        pass

    try:
        if closed_road_ids:
            b_orig = _nearest_graph_node(origin_lat, origin_lng, largest_cc, node_coords)
            b_dest = _nearest_graph_node(dest_lat, dest_lng, largest_cc, node_coords)
        else:
            b_orig, b_dest = origin_node, dest_node
        path_short = nx.shortest_path(main_graph, b_orig, b_dest, weight="length_meters")
        short_opt = _extract_route_details(
            main_graph,
            path_short,
            node_coords,
            road_acc_by_id,
            inc_by_road,
            "SHORTEST_BASELINE",
            "Shortest OSM Baseline Path",
        )
        if not routes or short_opt.coordinates != routes[0].coordinates:
            routes.append(short_opt)
    except nx.NetworkXNoPath:
        pass

    if primary_edges:
        def detour_weight(u, v, d):
            w = hazard_weight(u, v, d)
            if (u, v) in primary_edges or (v, u) in primary_edges:
                w *= 2.4
            return w

        try:
            path_alt = nx.shortest_path(safe_graph, origin_node, dest_node, weight=detour_weight)
            alt_opt = _extract_route_details(
                safe_graph,
                path_alt,
                node_coords,
                road_acc_by_id,
                inc_by_road,
                "ALTERNATIVE_DETOUR",
                "Alternative Detour Corridor",
            )
            if all(alt_opt.coordinates != r.coordinates for r in routes):
                routes.append(alt_opt)
        except nx.NetworkXNoPath:
            pass

    return {
        "origin": {"latitude": origin_lat, "longitude": origin_lng},
        "destination": {"latitude": dest_lat, "longitude": dest_lng},
        "closed_segments_excluded": closed_segments_excluded,
        "safety_disclaimer": SAFETY_DISCLAIMER,
        "routes": [
            {
                "strategy": r.strategy,
                "label": r.label,
                "passable": r.passable,
                "distance_meters": r.distance_meters,
                "estimated_minutes": r.estimated_minutes,
                "warnings": r.warnings,
                "road_names": r.road_names,
                "geometry": {"type": "LineString", "coordinates": r.coordinates},
            }
            for r in routes
        ],
    }
