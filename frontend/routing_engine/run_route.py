import argparse
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = BASE_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from astar import astar_search
from graph_builder import (
    GRAPH_CACHE_FILE,
    LAST_ROUTE_FILE,
    build_graph_cache,
    ensure_data_dir,
    haversine_m,
    load_or_build_graph,
    nearest_track_point,
    reconstruct_path_geometry,
    snap_input_to_graph,
)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-lat", type=float, required=True)
    parser.add_argument("--start-lon", type=float, required=True)
    parser.add_argument("--end-lat", type=float, required=True)
    parser.add_argument("--end-lon", type=float, required=True)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Rebuild the cached graph instead of reusing the existing cache.",
    )
    return parser.parse_args()


def build_result(graph, start_input, end_input, start_snap, end_snap, path_node_ids):
    coordinates = reconstruct_path_geometry(graph, path_node_ids, start_snap, end_snap)
    path_distance_m = 0.0
    for left, right in zip(coordinates, coordinates[1:]):
        path_distance_m += haversine_m(left[1], left[0], right[1], right[0])

    start_to_graph_m = haversine_m(
        start_input[0],
        start_input[1],
        start_snap["snapped_point"]["lat"],
        start_snap["snapped_point"]["lon"],
    )
    end_to_graph_m = haversine_m(
        end_input[0],
        end_input[1],
        end_snap["snapped_point"]["lat"],
        end_snap["snapped_point"]["lon"],
    )

    route_sequence = []
    previous_track_id = None
    for node_id in path_node_ids:
        if node_id.startswith("__virtual__"):
            continue
        track_id = graph["nodes"][node_id]["track_id"]
        if track_id == previous_track_id:
            continue
        previous_track_id = track_id
        route_sequence.append(
            {
                "track_id": track_id,
                "track_title": graph["tracks"].get(track_id, {}).get("title"),
            }
        )

    used_tracks = []
    seen_tracks = set()
    for route in route_sequence:
        if route["track_id"] in seen_tracks:
            continue
        seen_tracks.add(route["track_id"])
        used_tracks.append(route)

    total_distance_m = start_to_graph_m + path_distance_m + end_to_graph_m

    return {
        "graph_cache": str(GRAPH_CACHE_FILE),
        "start_input": {"lat": start_input[0], "lon": start_input[1]},
        "end_input": {"lat": end_input[0], "lon": end_input[1]},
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


def main():
    args = parse_args()
    ensure_data_dir()
    graph = load_or_build_graph(refresh=args.refresh)

    start_input = (args.start_lat, args.start_lon)
    end_input = (args.end_lat, args.end_lon)

    start_snap = snap_input_to_graph(graph, args.start_lat, args.start_lon, "__virtual__start")
    end_snap = snap_input_to_graph(graph, args.end_lat, args.end_lon, "__virtual__end")

    path_node_ids, total_cost = astar_search(
        graph,
        start_snap["virtual_node_id"],
        end_snap["virtual_node_id"],
    )

    if not path_node_ids:
        raise RuntimeError("No path could be found between the snapped graph points.")

    result = build_result(graph, start_input, end_input, start_snap, end_snap, path_node_ids)
    with LAST_ROUTE_FILE.open("w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, ensure_ascii=False)

    print(f"Graph cache: {GRAPH_CACHE_FILE}")
    print(
        f"Start snapped to track point at {start_snap['snapped_point']['lat']:.6f}, "
        f"{start_snap['snapped_point']['lon']:.6f}"
    )
    print(
        f"End snapped to track point at {end_snap['snapped_point']['lat']:.6f}, "
        f"{end_snap['snapped_point']['lon']:.6f}"
    )
    print(f"Total distance: {result['total_distance_km']:.3f} km")
    print(f"Path nodes: {len(path_node_ids)}")
    print(f"Saved latest route to {LAST_ROUTE_FILE}")


if __name__ == "__main__":
    main()
