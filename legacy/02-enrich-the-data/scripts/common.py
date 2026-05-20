import json
import math
from pathlib import Path

from shapely.geometry import LineString, MultiLineString
from shapely.ops import transform
from shapely.wkt import loads as load_wkt

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
DATA_DIR = BASE_DIR / "data"
REPO_DIR = BASE_DIR.parent

INPUT_HIKES_FILE = REPO_DIR / "01-get-the-data" / "spatialdata_hiking.json"
FILTERED_HIKES_FILE = DATA_DIR / "spatialdata_hiking_major_cities_30km_min3km.json"
FILTER_SUMMARY_FILE = DATA_DIR / "filter_summary_major_cities_30km_min3km.json"
ENRICHED_TRACKS_FILE = DATA_DIR / "enriched_tracks.json"
ENRICHMENT_SUMMARY_FILE = DATA_DIR / "enrichment_summary.json"

CITY_RADIUS_KM = 30
MIN_ROUTE_LENGTH_KM = 5

TARGET_PLACES = [
    {"name": "Bolzano", "lat": 46.49830, "lon": 11.35476},
    {"name": "Merano", "lat": 46.67018, "lon": 11.15940},
    {"name": "Vipiteno", "lat": 46.89530, "lon": 11.43310},
    {"name": "Brixen", "lat": 46.71587, "lon": 11.65716},
    {"name": "Plan de Corones", "lat": 46.73800, "lon": 11.95590},
    {"name": "Val Gardena", "lat": 46.56800, "lon": 11.70700},
    {"name": "Obereggen", "lat": 46.36900, "lon": 11.70880},
    {"name": "Val Pusteria", "lat": 46.73200, "lon": 12.21800},
]

ENRICHMENT_CONFIG = {
    "gastronomy": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "eating drinking",
        "distance_m": 300,
        "filename": "poi_gastronomy.json",
    },
    "parks": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "parks",
        "distance_m": 400,
        "filename": "poi_parks.json",
    },
    "castles": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "castles",
        "distance_m": 800,
        "filename": "poi_castles.json",
    },
    "churches": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "churches chapels religious centres",
        "distance_m": 500,
        "filename": "poi_churches.json",
    },
    "water_points": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "refill points for drinking water",
        "distance_m": 500,
        "filename": "poi_water_points.json",
    },
    "accommodations": {
        "endpoint": "Accommodation",
        "distance_m": 500,
        "filename": "accommodations_long_routes.json",
        "min_route_length_km": 50,
    },
}


def ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, payload):
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def haversine_km(lat1, lon1, lat2, lon2):
    earth_radius_km = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * earth_radius_km * math.asin(math.sqrt(a))


def segment_length_km(coords):
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(coords, coords[1:]):
        total += haversine_km(lat1, lon1, lat2, lon2)
    return total


def route_length_km(wkt_text):
    geometry = load_wkt(wkt_text)
    if isinstance(geometry, LineString):
        return segment_length_km(list(geometry.coords))
    if isinstance(geometry, MultiLineString):
        return sum(segment_length_km(list(line.coords)) for line in geometry.geoms)
    return None


def nearby_place_matches(lat, lon):
    matches = []
    for place in TARGET_PLACES:
        distance_km = haversine_km(lat, lon, place["lat"], place["lon"])
        if distance_km <= CITY_RADIUS_KM:
            matches.append(
                {"name": place["name"], "distance_km": round(distance_km, 2)}
            )
    matches.sort(key=lambda place: place["distance_km"])
    return matches


def track_title(item):
    detail = item.get("Detail") or {}
    for lang in ("it", "de", "en"):
        title = (detail.get(lang) or {}).get("Title")
        if title:
            return title
    return item.get("Shortname") or item.get("Id") or "Untitled track"


def poi_title(item):
    detail = item.get("Detail") or {}
    for lang in ("it", "de", "en"):
        title = (detail.get(lang) or {}).get("Title")
        if title:
            return title
    return item.get("Shortname") or item.get("Id") or "Untitled poi"


def first_gps_position(item):
    for point in item.get("GpsInfo") or []:
        lat = point.get("Latitude")
        lon = point.get("Longitude")
        if lat is not None and lon is not None:
            return lat, lon
    return None, None


def local_projection_center(tracks):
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


def project_geometry(geometry, center_lat, center_lon):
    meters_per_lat = 111_320
    meters_per_lon = meters_per_lat * math.cos(math.radians(center_lat))

    def project(x, y, z=None):
        return (
            (x - center_lon) * meters_per_lon,
            (y - center_lat) * meters_per_lat,
        )

    return transform(project, geometry)


def polygon_wkt_from_tracks(tracks, buffer_km=2):
    min_lat = float("inf")
    min_lon = float("inf")
    max_lat = float("-inf")
    max_lon = float("-inf")

    for track in tracks:
        geometry_text = ((track.get("Geo") or {}).get("track") or {}).get("Geometry")
        if not geometry_text:
            continue
        geometry = load_wkt(geometry_text)
        bounds = geometry.bounds
        min_lon = min(min_lon, bounds[0])
        min_lat = min(min_lat, bounds[1])
        max_lon = max(max_lon, bounds[2])
        max_lat = max(max_lat, bounds[3])

    if min_lat == float("inf"):
        raise RuntimeError("No track geometries available to build bbox polygon.")

    center_lat = (min_lat + max_lat) / 2
    lat_buffer = buffer_km / 111.32
    lon_buffer = buffer_km / (111.32 * math.cos(math.radians(center_lat)))

    min_lat -= lat_buffer
    max_lat += lat_buffer
    min_lon -= lon_buffer
    max_lon += lon_buffer

    polygon_wkt = (
        f"POLYGON (("
        f"{min_lon:.6f} {min_lat:.6f}, "
        f"{max_lon:.6f} {min_lat:.6f}, "
        f"{max_lon:.6f} {max_lat:.6f}, "
        f"{min_lon:.6f} {max_lat:.6f}, "
        f"{min_lon:.6f} {min_lat:.6f}"
        f"))"
    )

    return {
        "polygon_wkt": polygon_wkt,
        "bounds": {
            "min_lat": min_lat,
            "min_lon": min_lon,
            "max_lat": max_lat,
            "max_lon": max_lon,
        },
    }
