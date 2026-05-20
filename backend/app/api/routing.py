"""
POST /v1/routing/plan

Accepts {start:{lat,lon}, end:{lat,lon}, profile:"hiking"} and returns
a route with GeoJSON coordinates, distance, and which trails are used.

Results are Redis-memoised by rounded snapped coordinates (5 dp ≈ 1 m).
"""

import json
import logging
from typing import Optional

import redis.asyncio as aioredis
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.config import settings
from app.services.routing.astar import astar_search
from app.services.routing.graph import (
    build_extra_edges,
    get_graph,
    haversine_m,
    is_graph_loaded,
    reconstruct_path_geometry,
    snap_to_graph,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["routing"])


# ── Request / Response models ─────────────────────────────────────────────────


class LatLon(BaseModel):
    lat: float
    lon: float


class RoutingRequest(BaseModel):
    start: LatLon
    end: LatLon
    profile: str = "hiking"


class UsedTrack(BaseModel):
    track_id: str
    track_title: Optional[str]


class RoutingResponse(BaseModel):
    start_input: LatLon
    end_input: LatLon
    graph_start_point: LatLon
    graph_end_point: LatLon
    start_to_graph_distance_m: float
    end_to_graph_distance_m: float
    path_distance_m: float
    path_node_count: int
    total_distance_km: float
    route_sequence: list[UsedTrack]
    used_tracks: list[UsedTrack]
    path_coordinates: list[list[float]]


# ── Redis helper ──────────────────────────────────────────────────────────────

_redis: Optional[aioredis.Redis] = None


def _get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.Redis(host=settings.REDIS_HOST, port=6379, decode_responses=True)
    return _redis


def _cache_key(start_snap: dict, end_snap: dict) -> str:
    ss = start_snap["snapped_point"]
    es = end_snap["snapped_point"]
    return (
        f"route:{ss['lat']:.5f}_{ss['lon']:.5f}:"
        f"{es['lat']:.5f}_{es['lon']:.5f}"
    )


# ── Result builder ────────────────────────────────────────────────────────────


def _build_result(
    graph: dict,
    start: LatLon,
    end: LatLon,
    start_snap: dict,
    end_snap: dict,
    path_node_ids: list[str],
) -> dict:
    coordinates = reconstruct_path_geometry(graph, path_node_ids, start_snap, end_snap)

    path_distance_m = sum(
        haversine_m(a[1], a[0], b[1], b[0]) for a, b in zip(coordinates, coordinates[1:])
    )

    start_to_graph_m = haversine_m(
        start.lat, start.lon,
        start_snap["snapped_point"]["lat"],
        start_snap["snapped_point"]["lon"],
    )
    end_to_graph_m = haversine_m(
        end.lat, end.lon,
        end_snap["snapped_point"]["lat"],
        end_snap["snapped_point"]["lon"],
    )

    vs = start_snap["virtual_id"]
    ve = end_snap["virtual_id"]

    route_sequence: list[dict] = []
    prev_track_id = None
    for nid in path_node_ids:
        if nid in (vs, ve):
            continue
        track_id = graph["nodes"][nid]["track_id"]
        if track_id == prev_track_id:
            continue
        prev_track_id = track_id
        route_sequence.append({
            "track_id": track_id,
            "track_title": graph["tracks"].get(track_id, {}).get("title"),
        })

    seen: set = set()
    used_tracks: list[dict] = []
    for item in route_sequence:
        if item["track_id"] in seen:
            continue
        seen.add(item["track_id"])
        used_tracks.append(item)

    total_distance_m = start_to_graph_m + path_distance_m + end_to_graph_m

    return {
        "start_input": {"lat": start.lat, "lon": start.lon},
        "end_input": {"lat": end.lat, "lon": end.lon},
        "graph_start_point": start_snap["snapped_point"],
        "graph_end_point": end_snap["snapped_point"],
        "start_to_graph_distance_m": round(start_to_graph_m, 3),
        "end_to_graph_distance_m": round(end_to_graph_m, 3),
        "path_distance_m": round(path_distance_m, 3),
        "path_node_count": len(path_node_ids),
        "total_distance_km": round(total_distance_m / 1000.0, 3),
        "route_sequence": route_sequence,
        "used_tracks": used_tracks,
        "path_coordinates": coordinates,
    }


# ── Endpoint ──────────────────────────────────────────────────────────────────


@router.post("/routing/plan", response_model=RoutingResponse)
async def plan_route(body: RoutingRequest):
    if not is_graph_loaded():
        raise HTTPException(
            status_code=503,
            detail="Routing graph is still loading — please retry in a moment",
        )

    graph = get_graph()

    # Snap start and end to nearest trail segment
    start_snap = snap_to_graph(graph, body.start.lat, body.start.lon, "__vs__")
    end_snap = snap_to_graph(graph, body.end.lat, body.end.lon, "__ve__")

    # Redis cache
    redis = _get_redis()
    cache_key = _cache_key(start_snap, end_snap)
    try:
        cached = await redis.get(cache_key)
        if cached:
            logger.debug("Routing cache hit: %s", cache_key)
            return json.loads(cached)
    except Exception as exc:
        logger.warning("Redis read error (continuing without cache): %s", exc)

    # Run A*
    extra_edges = build_extra_edges(start_snap, end_snap)
    path_node_ids, _cost = astar_search(
        graph, start_snap["virtual_id"], end_snap["virtual_id"], extra_edges
    )

    if not path_node_ids:
        raise HTTPException(
            status_code=404,
            detail="No path found between the given coordinates — try points closer to hiking trails",
        )

    result = _build_result(graph, body.start, body.end, start_snap, end_snap, path_node_ids)

    # Cache for 1 hour
    try:
        await redis.set(cache_key, json.dumps(result), ex=3600)
    except Exception as exc:
        logger.warning("Redis write error (continuing without cache): %s", exc)

    return result
