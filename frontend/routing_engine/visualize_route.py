import json
from pathlib import Path

import folium
from shapely.geometry import LineString, MultiLineString
from shapely.wkt import loads as load_wkt

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPO_DIR = BASE_DIR.parent

LAST_ROUTE_FILE = DATA_DIR / "last_route.json"
TRACKS_FILE = (
    REPO_DIR / "02-enrich-the-data" / "data" / "spatialdata_hiking_major_cities_30km_min3km.json"
)
OUTPUT_FILE = DATA_DIR / "last_route_map.html"


def load_json(path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def iter_lines(geometry):
    if isinstance(geometry, LineString):
        yield list(geometry.coords)
        return
    if isinstance(geometry, MultiLineString):
        for line in geometry.geoms:
            yield list(line.coords)


def add_track_geometry(map_obj, track, color, weight, opacity, tooltip):
    geometry_text = ((track.get("Geo") or {}).get("track") or {}).get("Geometry")
    if not geometry_text:
        return

    geometry = load_wkt(geometry_text)
    for coords in iter_lines(geometry):
        latlon = [[lat, lon] for lon, lat in coords]
        folium.PolyLine(
            latlon,
            color=color,
            weight=weight,
            opacity=opacity,
            tooltip=tooltip,
        ).add_to(map_obj)


def add_point(map_obj, lat, lon, color, tooltip, icon="info-sign"):
    folium.Marker(
        [lat, lon],
        tooltip=tooltip,
        icon=folium.Icon(color=color, icon=icon),
    ).add_to(map_obj)


def main():
    route = load_json(LAST_ROUTE_FILE)
    tracks = load_json(TRACKS_FILE)
    track_lookup = {track["Id"]: track for track in tracks}

    center_lat = (
        route["start_input"]["lat"]
        + route["end_input"]["lat"]
        + route["graph_start_point"]["lat"]
        + route["graph_end_point"]["lat"]
    ) / 4.0
    center_lon = (
        route["start_input"]["lon"]
        + route["end_input"]["lon"]
        + route["graph_start_point"]["lon"]
        + route["graph_end_point"]["lon"]
    ) / 4.0

    map_obj = folium.Map(location=[center_lat, center_lon], zoom_start=10, control_scale=True)

    used_tracks_group = folium.FeatureGroup(name="Used Track Geometries", show=True)
    shortest_path_group = folium.FeatureGroup(name="Shortest Path", show=True)
    points_group = folium.FeatureGroup(name="Input and Snapped Points", show=True)

    for route_entry in route.get("used_tracks", []):
        track = track_lookup.get(route_entry["track_id"])
        if not track:
            continue
        tooltip = f"{route_entry['track_title'] or route_entry['track_id']}"
        add_track_geometry(
            used_tracks_group,
            track,
            color="#5b6c7a",
            weight=4,
            opacity=0.45,
            tooltip=tooltip,
        )

    path_coordinates = route.get("path_coordinates") or []
    if len(path_coordinates) >= 2:
        folium.PolyLine(
            [[lat, lon] for lon, lat in path_coordinates],
            color="#d9480f",
            weight=6,
            opacity=0.95,
            tooltip=f"Shortest path • {route['total_distance_km']} km",
        ).add_to(shortest_path_group)

    add_point(
        points_group,
        route["start_input"]["lat"],
        route["start_input"]["lon"],
        color="green",
        tooltip="Start input",
        icon="play",
    )
    add_point(
        points_group,
        route["graph_start_point"]["lat"],
        route["graph_start_point"]["lon"],
        color="lightgreen",
        tooltip=f"Graph start point • {route['start_to_graph_distance_m']} m from input",
        icon="record",
    )
    add_point(
        points_group,
        route["end_input"]["lat"],
        route["end_input"]["lon"],
        color="red",
        tooltip="End input",
        icon="stop",
    )
    add_point(
        points_group,
        route["graph_end_point"]["lat"],
        route["graph_end_point"]["lon"],
        color="pink",
        tooltip=f"Graph end point • {route['end_to_graph_distance_m']} m from input",
        icon="record",
    )

    used_tracks_group.add_to(map_obj)
    shortest_path_group.add_to(map_obj)
    points_group.add_to(map_obj)
    folium.LayerControl(collapsed=False).add_to(map_obj)

    bounds = [
        [route["start_input"]["lat"], route["start_input"]["lon"]],
        [route["end_input"]["lat"], route["end_input"]["lon"]],
        [route["graph_start_point"]["lat"], route["graph_start_point"]["lon"]],
        [route["graph_end_point"]["lat"], route["graph_end_point"]["lon"]],
    ]
    if path_coordinates:
        bounds.extend([[lat, lon] for lon, lat in path_coordinates])
    map_obj.fit_bounds(bounds)

    title_html = f"""
    <div style="position: fixed; top: 14px; left: 50px; z-index: 9999; background: rgba(255,255,255,0.92);
                padding: 10px 14px; border-radius: 10px; box-shadow: 0 8px 24px rgba(0,0,0,0.16);
                font-family: Arial, sans-serif; font-size: 14px;">
      <strong>Latest Route</strong><br>
      Total distance: {route['total_distance_km']} km<br>
      Graph path: {round(route['path_distance_m'] / 1000.0, 3)} km
    </div>
    """
    map_obj.get_root().html.add_child(folium.Element(title_html))

    map_obj.save(str(OUTPUT_FILE))
    print(f"Saved route map to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
