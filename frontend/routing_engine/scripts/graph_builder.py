import math
import pickle
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import transform
from shapely.strtree import STRtree
from shapely.wkt import loads as load_wkt

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
REPO_DIR = BASE_DIR.parent.parent
INPUT_TRACKS_FILE = (
    REPO_DIR / "02-enrich-the-data" / "data" / "spatialdata_hiking_major_cities_30km_min3km.json"
)
GRAPH_CACHE_FILE = DATA_DIR / "graph_cache.pkl"
LAST_ROUTE_FILE = DATA_DIR / "last_route.json"

SAMPLE_DISTANCE_M = 100.0
CONNECT_DISTANCE_M = 100.0


def ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def haversine_m(lat1, lon1, lat2, lon2):
    earth_radius_m = 6_371_008.8
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * earth_radius_m * math.asin(math.sqrt(a))


def local_projection(center_lat, center_lon):
    meters_per_lat = 111_320.0
    meters_per_lon = meters_per_lat * math.cos(math.radians(center_lat))

    def project_xy(lon, lat):
        return (
            (lon - center_lon) * meters_per_lon,
            (lat - center_lat) * meters_per_lat,
        )

    def unproject_xy(x, y):
        return (
            (x / meters_per_lon) + center_lon,
            (y / meters_per_lat) + center_lat,
        )

    return project_xy, unproject_xy


def sample_linestring(coords, sample_distance_m):
    if len(coords) < 2:
        return coords

    samples = [coords[0]]
    next_sample_distance = sample_distance_m
    accumulated = 0.0

    for start, end in zip(coords, coords[1:]):
        segment_distance = haversine_m(start[1], start[0], end[1], end[0])
        if segment_distance == 0:
            continue

        while accumulated + segment_distance >= next_sample_distance:
            fraction = (next_sample_distance - accumulated) / segment_distance
            lon = start[0] + (end[0] - start[0]) * fraction
            lat = start[1] + (end[1] - start[1]) * fraction
            samples.append((lon, lat))
            next_sample_distance += sample_distance_m

        accumulated += segment_distance

    if samples[-1] != coords[-1]:
        samples.append(coords[-1])

    return samples


def iter_track_lines(geometry):
    if isinstance(geometry, LineString):
        yield list(geometry.coords)
        return
    if isinstance(geometry, MultiLineString):
        for line in geometry.geoms:
            yield list(line.coords)


def load_tracks():
    import json

    with INPUT_TRACKS_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def track_title(track):
    detail = track.get("Detail") or {}
    for lang in ("it", "de", "en"):
        title = (detail.get(lang) or {}).get("Title")
        if title:
            return title
    return track.get("Shortname") or track.get("Id") or "Untitled track"


def track_center(tracks):
    latitudes = []
    longitudes = []
    for track in tracks:
        position = (track.get("Geo") or {}).get("position") or {}
        lat = position.get("Latitude")
        lon = position.get("Longitude")
        if lat is not None and lon is not None:
            latitudes.append(lat)
            longitudes.append(lon)

    return sum(latitudes) / len(latitudes), sum(longitudes) / len(longitudes)


def add_edge(adjacency, left_node_id, right_node_id, distance_m, edge_kind):
    adjacency[left_node_id].append(
        {
            "to": right_node_id,
            "distance_m": round(distance_m, 3),
            "kind": edge_kind,
        }
    )


def record_from_tree_entry(entry, geometries, lookup):
    if hasattr(entry, "wkb"):
        geometry = entry
    else:
        geometry = geometries[int(entry)]
    return lookup[geometry.wkb]


def build_graph_cache(refresh=False):
    ensure_data_dir()
    tracks = load_tracks()
    center_lat, center_lon = track_center(tracks)
    project_xy, unproject_xy = local_projection(center_lat, center_lon)

    nodes = {}
    adjacency = defaultdict(list)
    tracks_meta = {}
    trail_segments = []
    projected_points = []
    point_records = []

    node_index = 0
    trail_edge_count = 0

    for track in tracks:
        track_id = track.get("Id")
        tracks_meta[track_id] = {
            "title": track_title(track),
            "source": track.get("Source"),
        }

        geometry_text = ((track.get("Geo") or {}).get("track") or {}).get("Geometry")
        if not geometry_text:
            continue

        geometry = load_wkt(geometry_text)
        for part_index, coords in enumerate(iter_track_lines(geometry)):
            sampled_coords = sample_linestring(coords, SAMPLE_DISTANCE_M)
            if len(sampled_coords) < 2:
                continue

            previous_node_id = None
            previous_coord = None
            for sample_index, (lon, lat) in enumerate(sampled_coords):
                node_id = f"n{node_index}"
                node_index += 1
                projected = project_xy(lon, lat)
                nodes[node_id] = {
                    "id": node_id,
                    "lon": lon,
                    "lat": lat,
                    "x": projected[0],
                    "y": projected[1],
                    "track_id": track_id,
                    "part_index": part_index,
                    "sample_index": sample_index,
                }

                point = Point(projected[0], projected[1])
                projected_points.append(point)
                point_records.append({"node_id": node_id, "point": point, "track_id": track_id})

                if previous_node_id is not None and previous_coord is not None:
                    distance_m = haversine_m(previous_coord[1], previous_coord[0], lat, lon)
                    add_edge(adjacency, previous_node_id, node_id, distance_m, "trail")
                    add_edge(adjacency, node_id, previous_node_id, distance_m, "trail")
                    trail_segments.append(
                        {
                            "start_node_id": previous_node_id,
                            "end_node_id": node_id,
                            "track_id": track_id,
                        }
                    )
                    trail_edge_count += 2

                previous_node_id = node_id
                previous_coord = (lon, lat)

    point_tree = STRtree(projected_points)
    point_lookup = {record["point"].wkb: record for record in point_records}
    connector_pairs = set()
    connector_edge_count = 0

    for record in point_records:
        point = record["point"]
        for entry in point_tree.query(point.buffer(CONNECT_DISTANCE_M)):
            other = record_from_tree_entry(entry, projected_points, point_lookup)
            if other["node_id"] == record["node_id"]:
                continue
            if other["track_id"] == record["track_id"]:
                continue

            left_id = record["node_id"]
            right_id = other["node_id"]
            pair_key = tuple(sorted((left_id, right_id)))
            if pair_key in connector_pairs:
                continue

            distance_m = point.distance(other["point"])
            if distance_m > CONNECT_DISTANCE_M:
                continue

            connector_pairs.add(pair_key)
            add_edge(adjacency, left_id, right_id, distance_m, "connector")
            add_edge(adjacency, right_id, left_id, distance_m, "connector")
            connector_edge_count += 2

    graph = {
        "metadata": {
            "built_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_file": str(INPUT_TRACKS_FILE),
            "source_mtime_ns": INPUT_TRACKS_FILE.stat().st_mtime_ns,
            "sample_distance_m": SAMPLE_DISTANCE_M,
            "connect_distance_m": CONNECT_DISTANCE_M,
            "track_count": len(tracks_meta),
            "node_count": len(nodes),
            "trail_segment_count": len(trail_segments),
            "trail_edge_count": trail_edge_count,
            "connector_edge_count": connector_edge_count,
            "center_lat": center_lat,
            "center_lon": center_lon,
        },
        "nodes": nodes,
        "adjacency": dict(adjacency),
        "tracks": tracks_meta,
        "trail_segments": trail_segments,
    }

    with GRAPH_CACHE_FILE.open("wb") as fh:
        pickle.dump(graph, fh)

    return graph


def load_graph_cache():
    with GRAPH_CACHE_FILE.open("rb") as fh:
        graph = pickle.load(fh)
    graph["distance_fn"] = haversine_m
    return graph


def load_or_build_graph(refresh=False):
    ensure_data_dir()
    if refresh or not GRAPH_CACHE_FILE.exists():
        graph = build_graph_cache(refresh=True)
    else:
        graph = load_graph_cache()
        source_mtime_ns = INPUT_TRACKS_FILE.stat().st_mtime_ns
        if graph["metadata"].get("source_mtime_ns") != source_mtime_ns:
            graph = build_graph_cache(refresh=True)

    if "distance_fn" not in graph:
        graph["distance_fn"] = haversine_m
    return graph


def project_graph_geometry(graph):
    center_lat = graph["metadata"]["center_lat"]
    center_lon = graph["metadata"]["center_lon"]

    meters_per_lat = 111_320.0
    meters_per_lon = meters_per_lat * math.cos(math.radians(center_lat))

    def project(x, y, z=None):
        return (
            (x - center_lon) * meters_per_lon,
            (y - center_lat) * meters_per_lat,
        )

    return transform, project


def segment_index(graph):
    transform_fn, project_fn = project_graph_geometry(graph)
    segment_geometries = []
    segment_records = []
    geometry_lookup = {}

    for segment in graph["trail_segments"]:
        start_node = graph["nodes"][segment["start_node_id"]]
        end_node = graph["nodes"][segment["end_node_id"]]
        line = LineString(
            [
                (start_node["lon"], start_node["lat"]),
                (end_node["lon"], end_node["lat"]),
            ]
        )
        projected_line = transform_fn(project_fn, line)
        segment_geometries.append(projected_line)
        record = {
            **segment,
            "geometry": projected_line,
        }
        segment_records.append(record)
        geometry_lookup[projected_line.wkb] = record

    return STRtree(segment_geometries), segment_geometries, geometry_lookup


def nearest_track_point(graph, lat, lon):
    transform_fn, project_fn = project_graph_geometry(graph)
    tree, segment_geometries, lookup = segment_index(graph)
    input_point = transform_fn(project_fn, Point(lon, lat))

    nearest_entry = tree.nearest(input_point)
    record = record_from_tree_entry(nearest_entry, segment_geometries, lookup)
    nearest_segment = record["geometry"]

    projected_distance = nearest_segment.project(input_point)
    snapped_point = nearest_segment.interpolate(projected_distance)
    start_node = graph["nodes"][record["start_node_id"]]
    end_node = graph["nodes"][record["end_node_id"]]
    segment_length_m = nearest_segment.length or 1.0

    start_weight = projected_distance
    end_weight = segment_length_m - projected_distance

    center_lat = graph["metadata"]["center_lat"]
    center_lon = graph["metadata"]["center_lon"]
    meters_per_lat = 111_320.0
    meters_per_lon = meters_per_lat * math.cos(math.radians(center_lat))
    snapped_lon = (snapped_point.x / meters_per_lon) + center_lon
    snapped_lat = (snapped_point.y / meters_per_lat) + center_lat

    return {
        "segment": record,
        "snapped_point": {"lat": snapped_lat, "lon": snapped_lon},
        "start_node_id": record["start_node_id"],
        "end_node_id": record["end_node_id"],
        "start_weight_m": round(start_weight, 3),
        "end_weight_m": round(end_weight, 3),
    }


def snap_input_to_graph(graph, lat, lon, virtual_node_id):
    snapped = nearest_track_point(graph, lat, lon)
    graph["nodes"][virtual_node_id] = {
        "id": virtual_node_id,
        "lat": snapped["snapped_point"]["lat"],
        "lon": snapped["snapped_point"]["lon"],
        "track_id": snapped["segment"]["track_id"],
        "part_index": None,
        "sample_index": None,
    }
    graph["adjacency"][virtual_node_id] = [
        {
            "to": snapped["start_node_id"],
            "distance_m": snapped["start_weight_m"],
            "kind": "snap",
        },
        {
            "to": snapped["end_node_id"],
            "distance_m": snapped["end_weight_m"],
            "kind": "snap",
        },
    ]

    graph["adjacency"].setdefault(snapped["start_node_id"], []).append(
        {
            "to": virtual_node_id,
            "distance_m": snapped["start_weight_m"],
            "kind": "snap",
        }
    )
    graph["adjacency"].setdefault(snapped["end_node_id"], []).append(
        {
            "to": virtual_node_id,
            "distance_m": snapped["end_weight_m"],
            "kind": "snap",
        }
    )

    snapped["virtual_node_id"] = virtual_node_id
    return snapped


def reconstruct_path_geometry(graph, path_node_ids, start_snap, end_snap):
    coordinates = []
    for index, node_id in enumerate(path_node_ids):
        if node_id == "__virtual__start":
            coordinates.append(
                [
                    start_snap["snapped_point"]["lon"],
                    start_snap["snapped_point"]["lat"],
                ]
            )
            continue
        if node_id == "__virtual__end":
            coordinates.append(
                [
                    end_snap["snapped_point"]["lon"],
                    end_snap["snapped_point"]["lat"],
                ]
            )
            continue

        node = graph["nodes"][node_id]
        point = [node["lon"], node["lat"]]
        if index == 0 or coordinates[-1] != point:
            coordinates.append(point)

    return coordinates
