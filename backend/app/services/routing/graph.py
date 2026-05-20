"""
Routing graph: built from Postgres once at startup, held as a module-level singleton.

Thread-safety: the singleton is set once (at startup) and then read-only.
All per-query state (virtual snap nodes) is handled via `extra_edges` dicts
passed to astar_search — the singleton is never mutated.

Shapely 2.x note: STRtree.query() and STRtree.nearest() return NumPy integer
indices, not geometry objects. All spatial lookups use positional indexing.
"""

import asyncio
import logging
import math
from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

import numpy as np
from shapely.geometry import LineString, MultiLineString, Point
from shapely.strtree import STRtree
from shapely.wkt import loads as load_wkt

logger = logging.getLogger(__name__)

# ── Module-level singleton ────────────────────────────────────────────────────

_graph: Optional[dict] = None


def get_graph() -> dict:
    if _graph is None:
        raise RuntimeError("Routing graph not loaded yet — try again in a moment")
    return _graph


def is_graph_loaded() -> bool:
    return _graph is not None


# ── Math helpers ──────────────────────────────────────────────────────────────


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6_371_008.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _local_projection(center_lat: float, center_lon: float):
    mpl = 111_320.0
    mplon = mpl * math.cos(math.radians(center_lat))

    def proj(lon: float, lat: float):
        return (lon - center_lon) * mplon, (lat - center_lat) * mpl

    return proj, mpl, mplon


def _sample_linestring(coords: list, step_m: float) -> list:
    if len(coords) < 2:
        return coords
    samples = [coords[0]]
    next_d = step_m
    acc = 0.0
    for a, b in zip(coords, coords[1:]):
        seg = haversine_m(a[1], a[0], b[1], b[0])
        if seg == 0:
            continue
        while acc + seg >= next_d:
            f = (next_d - acc) / seg
            samples.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            next_d += step_m
        acc += seg
    if samples[-1] != coords[-1]:
        samples.append(coords[-1])
    return samples


def _iter_lines(geometry):
    if isinstance(geometry, LineString):
        yield list(geometry.coords)
    elif isinstance(geometry, MultiLineString):
        for line in geometry.geoms:
            yield list(line.coords)


# ── Graph builder (runs synchronously in a thread pool) ───────────────────────

SAMPLE_DISTANCE_M = 100.0
CONNECT_DISTANCE_M = 100.0


def _build_graph(rows: list) -> dict:
    """
    rows: list of (id: str, title: dict, geom_wkt: str)
    Returns the fully-built graph dict with pre-computed STRtree for snapping.
    """
    logger.info("Building routing graph from %d activities …", len(rows))
    t0 = datetime.now(timezone.utc)

    # Compute center from first valid point of each geometry
    lats, lons = [], []
    for _id, _title, geom_wkt in rows:
        if not geom_wkt:
            continue
        try:
            g = load_wkt(geom_wkt)
            coords = list(g.coords) if isinstance(g, LineString) else list(g.geoms[0].coords)
            if coords:
                lons.append(coords[0][0])
                lats.append(coords[0][1])
        except Exception:
            pass

    if not lats:
        raise RuntimeError("No valid geometries found in DB to build routing graph")

    center_lat = sum(lats) / len(lats)
    center_lon = sum(lons) / len(lons)
    proj, mpl, mplon = _local_projection(center_lat, center_lon)

    nodes: dict = {}
    adjacency: dict = defaultdict(list)
    tracks_meta: dict = {}
    trail_segments: list = []

    # Parallel lists: projected_points[i] corresponds to point_records[i]
    projected_points: list = []
    point_records: list = []   # [{node_id, track_id}]

    node_index = 0

    def _title_str(title_json) -> str:
        if isinstance(title_json, dict):
            for lang in ("it", "de", "en"):
                v = title_json.get(lang)
                if v:
                    return v
        return str(title_json) if title_json else "Untitled"

    for activity_id, title_json, geom_wkt in rows:
        if not geom_wkt:
            continue
        try:
            geometry = load_wkt(geom_wkt)
        except Exception:
            continue

        tracks_meta[activity_id] = {"title": _title_str(title_json)}

        for part_idx, coords in enumerate(_iter_lines(geometry)):
            sampled = _sample_linestring(coords, SAMPLE_DISTANCE_M)
            if len(sampled) < 2:
                continue

            prev_nid = None
            prev_coord = None
            for s_idx, (lon, lat) in enumerate(sampled):
                nid = f"n{node_index}"
                node_index += 1
                px, py = proj(lon, lat)
                nodes[nid] = {
                    "id": nid,
                    "lon": lon,
                    "lat": lat,
                    "x": px,
                    "y": py,
                    "track_id": activity_id,
                    "part_index": part_idx,
                    "sample_index": s_idx,
                }
                projected_points.append(Point(px, py))
                point_records.append({"node_id": nid, "track_id": activity_id})

                if prev_nid is not None:
                    d = haversine_m(prev_coord[1], prev_coord[0], lat, lon)
                    adjacency[prev_nid].append({"to": nid, "distance_m": round(d, 3), "kind": "trail"})
                    adjacency[nid].append({"to": prev_nid, "distance_m": round(d, 3), "kind": "trail"})
                    trail_segments.append({
                        "start_node_id": prev_nid,
                        "end_node_id": nid,
                        "track_id": activity_id,
                    })

                prev_nid = nid
                prev_coord = (lon, lat)

    logger.info("Nodes: %d  Segments: %d  — building spatial index …", len(nodes), len(trail_segments))

    # Inter-trail connectors using STRtree (Shapely 2.x: query returns int indices)
    point_tree = STRtree(projected_points)
    connector_pairs: set = set()

    for i, rec in enumerate(point_records):
        pt = projected_points[i]
        # query returns array of integer indices of candidates within buffer
        candidate_indices = point_tree.query(pt.buffer(CONNECT_DISTANCE_M))
        for j in candidate_indices:
            j = int(j)
            if j == i:
                continue
            other_rec = point_records[j]
            if other_rec["track_id"] == rec["track_id"]:
                continue
            pair = (min(i, j), max(i, j))
            if pair in connector_pairs:
                continue
            d = pt.distance(projected_points[j])
            if d > CONNECT_DISTANCE_M:
                continue
            connector_pairs.add(pair)
            nid_a, nid_b = rec["node_id"], other_rec["node_id"]
            adjacency[nid_a].append({"to": nid_b, "distance_m": round(d, 3), "kind": "connector"})
            adjacency[nid_b].append({"to": nid_a, "distance_m": round(d, 3), "kind": "connector"})

    logger.info("Connectors: %d pairs", len(connector_pairs))

    # Build segment STRtree for snapping — parallel lists seg_geoms[i] / seg_records[i]
    seg_geoms: list = []
    seg_records: list = []
    for seg in trail_segments:
        sn = nodes[seg["start_node_id"]]
        en = nodes[seg["end_node_id"]]
        line = LineString([(sn["x"], sn["y"]), (en["x"], en["y"])])
        seg_geoms.append(line)
        seg_records.append(seg)

    seg_tree = STRtree(seg_geoms)

    elapsed = (datetime.now(timezone.utc) - t0).total_seconds()
    logger.info(
        "Graph built in %.1fs: %d nodes, %d trail segs, %d connector pairs",
        elapsed, len(nodes), len(trail_segments), len(connector_pairs),
    )

    return {
        "metadata": {
            "built_at_utc": t0.isoformat(),
            "track_count": len(tracks_meta),
            "node_count": len(nodes),
            "trail_segment_count": len(trail_segments),
            "connector_pair_count": len(connector_pairs),
            "center_lat": center_lat,
            "center_lon": center_lon,
            "sample_distance_m": SAMPLE_DISTANCE_M,
            "connect_distance_m": CONNECT_DISTANCE_M,
        },
        "nodes": nodes,
        "adjacency": dict(adjacency),
        "tracks": tracks_meta,
        "trail_segments": trail_segments,
        # Snap helpers
        "_seg_tree": seg_tree,
        "_seg_geoms": seg_geoms,
        "_seg_records": seg_records,
        "_proj": proj,
        "_mpl": mpl,
        "_mplon": mplon,
        "_center_lat": center_lat,
        "_center_lon": center_lon,
        "distance_fn": haversine_m,
    }


# ── Async loader (called from FastAPI lifespan) ───────────────────────────────


async def build_and_load_graph(session) -> None:
    """
    Fetch activities from Postgres and build the in-memory routing graph.
    Runs the CPU-heavy build step in a thread-pool executor.
    Sets the module-level _graph singleton when done.
    """
    global _graph
    from sqlalchemy import text

    logger.info("Fetching activity geometries from Postgres …")
    result = await session.execute(
        text(
            "SELECT id, title, ST_AsText(geom) AS geom_wkt "
            "FROM activity "
            "WHERE kind = 'hiking' AND geom IS NOT NULL"
        )
    )
    rows = result.all()
    logger.info("Fetched %d rows — starting graph build in thread pool …", len(rows))

    loop = asyncio.get_event_loop()
    graph = await loop.run_in_executor(None, _build_graph, rows)
    _graph = graph
    logger.info("Routing graph ready ✓")


# ── Snap helper (no mutation of the singleton) ────────────────────────────────


def snap_to_graph(
    graph: dict,
    lat: float,
    lon: float,
    virtual_id: str,
) -> dict:
    """
    Snap a lat/lon to the nearest trail segment.
    Returns snap info + extra adjacency edges for the virtual node.
    Does NOT mutate the graph singleton.
    """
    proj = graph["_proj"]
    mpl: float = graph["_mpl"]
    mplon: float = graph["_mplon"]
    center_lat: float = graph["_center_lat"]
    center_lon: float = graph["_center_lon"]
    seg_tree: STRtree = graph["_seg_tree"]
    seg_geoms: list = graph["_seg_geoms"]
    seg_records: list = graph["_seg_records"]

    px, py = proj(lon, lat)
    input_pt = Point(px, py)

    # STRtree.nearest returns a single integer index in Shapely 2.x
    nearest_idx = int(seg_tree.nearest(input_pt))
    nearest_geom: LineString = seg_geoms[nearest_idx]
    seg = seg_records[nearest_idx]

    proj_dist = nearest_geom.project(input_pt)
    snapped_pt = nearest_geom.interpolate(proj_dist)
    seg_len = nearest_geom.length or 1.0

    snap_lon = snapped_pt.x / mplon + center_lon
    snap_lat = snapped_pt.y / mpl + center_lat

    start_weight = round(proj_dist, 3)
    end_weight = round(seg_len - proj_dist, 3)

    return {
        "snapped_point": {"lat": snap_lat, "lon": snap_lon},
        "start_node_id": seg["start_node_id"],
        "end_node_id": seg["end_node_id"],
        "start_weight_m": start_weight,
        "end_weight_m": end_weight,
        "virtual_id": virtual_id,
    }


def build_extra_edges(start_snap: dict, end_snap: dict) -> dict:
    """
    Build the extra_edges dict for astar_search, encoding the two virtual
    snap nodes without touching the graph singleton.
    """
    vs = start_snap["virtual_id"]
    ve = end_snap["virtual_id"]

    extra: dict = {
        "__nodes__": {
            vs: start_snap["snapped_point"],
            ve: end_snap["snapped_point"],
        },
        vs: [
            {"to": start_snap["start_node_id"], "distance_m": start_snap["start_weight_m"], "kind": "snap"},
            {"to": start_snap["end_node_id"], "distance_m": start_snap["end_weight_m"], "kind": "snap"},
        ],
        ve: [
            {"to": end_snap["start_node_id"], "distance_m": end_snap["start_weight_m"], "kind": "snap"},
            {"to": end_snap["end_node_id"], "distance_m": end_snap["end_weight_m"], "kind": "snap"},
        ],
        # Back-edges from graph nodes to virtual start
        start_snap["start_node_id"]: [
            {"to": vs, "distance_m": start_snap["start_weight_m"], "kind": "snap"}
        ],
        start_snap["end_node_id"]: [
            {"to": vs, "distance_m": start_snap["end_weight_m"], "kind": "snap"}
        ],
    }

    # Back-edges from graph nodes to virtual end (extend if node already has snap entry)
    for nid, weight in (
        (end_snap["start_node_id"], end_snap["start_weight_m"]),
        (end_snap["end_node_id"], end_snap["end_weight_m"]),
    ):
        if nid not in extra:
            extra[nid] = []
        extra[nid].append({"to": ve, "distance_m": weight, "kind": "snap"})

    return extra


def reconstruct_path_geometry(
    graph: dict,
    path_node_ids: list,
    start_snap: dict,
    end_snap: dict,
) -> list:
    vs = start_snap["virtual_id"]
    ve = end_snap["virtual_id"]
    coords = []
    for nid in path_node_ids:
        if nid == vs:
            p = start_snap["snapped_point"]
            coords.append([p["lon"], p["lat"]])
        elif nid == ve:
            p = end_snap["snapped_point"]
            coords.append([p["lon"], p["lat"]])
        else:
            node = graph["nodes"][nid]
            pt = [node["lon"], node["lat"]]
            if not coords or coords[-1] != pt:
                coords.append(pt)
    return coords
