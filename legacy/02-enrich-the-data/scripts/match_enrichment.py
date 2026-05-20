import json
import sys
from collections import Counter
from urllib.parse import urlencode
from urllib.request import urlopen

from shapely.geometry import Point
from shapely.strtree import STRtree
from shapely.wkt import loads as load_wkt

from common import (
    DATA_DIR,
    ENRICHED_TRACKS_FILE,
    ENRICHMENT_CONFIG,
    ENRICHMENT_SUMMARY_FILE,
    FILTERED_HIKES_FILE,
    ensure_data_dir,
    first_gps_position,
    load_json,
    local_projection_center,
    poi_title,
    polygon_wkt_from_tracks,
    project_geometry,
    save_json,
    track_title,
)

API_BASE_URL = "https://tourism.api.opendatahub.com/v1"
PAGE_SIZE = 200


def raw_output_path(filename):
    return DATA_DIR / filename


def fetch_page(endpoint, query):
    url = f"{API_BASE_URL}/{endpoint}?{urlencode(query)}"
    with urlopen(url, timeout=60) as response:
        return json.load(response)


def fetch_all_items(endpoint, query):
    page = 1
    items = []

    while True:
        payload = fetch_page(
            endpoint,
            {
                **query,
                "pagesize": PAGE_SIZE,
                "pagenumber": page,
            },
        )
        items.extend(payload.get("Items") or [])
        total_pages = payload.get("TotalPages") or 1
        if page >= total_pages:
            break
        page += 1

    return items


def build_fetch_query(config, polygon_wkt):
    query = {"polygon": polygon_wkt}
    if config["endpoint"] == "Accommodation":
        query["fields"] = "Id,Shortname,Source,GpsInfo,Detail,ContactInfos"
    elif config["endpoint"] == "ODHActivityPoi":
        query["fields"] = "Id,Shortname,Source,GpsInfo,Detail,TagIds,ContactInfos"
    if "tagfilter" in config:
        query["tagfilter"] = config["tagfilter"]
    return query


def fetch_enrichment_datasets(tracks, refresh=False):
    fetched = {}
    for category, config in ENRICHMENT_CONFIG.items():
        min_route_length_km = config.get("min_route_length_km", 0)
        category_tracks = [
            track
            for track in tracks
            if (track.get("RouteLengthKm") or 0) >= min_route_length_km
        ]

        if not category_tracks:
            output_path = raw_output_path(config["filename"])
            items = []
            save_json(output_path, items)
            fetched[category] = {
                "items": items,
                "output_path": output_path,
                "area": None,
                "eligible_track_count": 0,
            }
            print(f"Skipped {category}: no eligible tracks")
            continue

        area = polygon_wkt_from_tracks(category_tracks)
        polygon_wkt = area["polygon_wkt"]
        output_path = raw_output_path(config["filename"])
        if output_path.exists() and not refresh:
            items = load_json(output_path)
            print(f"Loaded {len(items)} cached {category} records from {output_path}")
        else:
            items = fetch_all_items(config["endpoint"], build_fetch_query(config, polygon_wkt))
            save_json(output_path, items)
            print(f"Fetched {len(items)} {category} records into {output_path}")
        save_json(output_path, items)
        fetched[category] = {
            "items": items,
            "output_path": output_path,
            "area": area,
            "eligible_track_count": len(category_tracks),
        }

    return fetched


def build_category_index(candidates, center_lat, center_lon):
    candidate_geometries = []
    candidate_records = []
    geometry_to_records = {}

    for item in candidates:
        lat, lon = first_gps_position(item)
        if lat is None or lon is None:
            continue

        projected_point = project_geometry(Point(lon, lat), center_lat, center_lon)
        candidate_geometries.append(projected_point)
        record = {
            "item": item,
            "lat": lat,
            "lon": lon,
            "projected_point": projected_point,
        }
        candidate_records.append(record)
        geometry_to_records.setdefault(projected_point.wkb, []).append(record)

    if not candidate_geometries:
        return None

    tree = STRtree(candidate_geometries)
    return {
        "tree": tree,
        "candidate_records": candidate_records,
        "geometry_to_records": geometry_to_records,
    }


def match_category(track_geometry, category_index, max_distance_m, center_lat, center_lon):
    if category_index is None:
        return []

    matches = []
    projected_track = project_geometry(track_geometry, center_lat, center_lon)
    tree = category_index["tree"]
    candidate_records = category_index["candidate_records"]
    geometry_to_records = category_index["geometry_to_records"]
    nearby_candidates = tree.query(projected_track.buffer(max_distance_m))

    for entry in nearby_candidates:
        if hasattr(entry, "wkb"):
            candidate_group = geometry_to_records.get(entry.wkb, [])
        else:
            candidate_group = [candidate_records[int(entry)]]

        for record in candidate_group:
            distance_m = projected_track.distance(record["projected_point"])
            if distance_m > max_distance_m:
                continue

            item = record["item"]
            match = {
                "Id": item.get("Id"),
                "Title": poi_title(item),
                "Source": item.get("Source"),
                "Latitude": record["lat"],
                "Longitude": record["lon"],
                "DistanceToTrackMeters": round(distance_m, 1),
            }
            if item.get("TagIds"):
                match["TagIds"] = item["TagIds"]
            if item.get("ContactInfos"):
                match["ContactInfos"] = item["ContactInfos"]
            matches.append(match)

    deduped = {}
    for match in matches:
        current = deduped.get(match["Id"])
        if current is None or match["DistanceToTrackMeters"] < current["DistanceToTrackMeters"]:
            deduped[match["Id"]] = match

    ordered = list(deduped.values())
    ordered.sort(key=lambda item: item["DistanceToTrackMeters"])
    return ordered


def enrich_tracks(tracks, datasets):
    center_lat, center_lon = local_projection_center(tracks)
    totals = Counter()
    tracks_with_matches = Counter()
    enriched_tracks = []
    category_indexes = {
        category: build_category_index(info["items"], center_lat, center_lon)
        for category, info in datasets.items()
    }

    for track in tracks:
        geometry_text = ((track.get("Geo") or {}).get("track") or {}).get("Geometry")
        if not geometry_text:
            continue

        track_geometry = load_wkt(geometry_text)
        route_length_km = track.get("RouteLengthKm")
        if route_length_km is None:
            route_length_km = 0

        category_matches = {}
        for category, config in ENRICHMENT_CONFIG.items():
            if route_length_km < config.get("min_route_length_km", 0):
                category_matches[category] = []
                continue

            matches = match_category(
                track_geometry,
                category_indexes[category],
                config["distance_m"],
                center_lat,
                center_lon,
            )
            category_matches[category] = matches
            totals[category] += len(matches)
            if matches:
                tracks_with_matches[category] += 1

        enriched_track = dict(track)
        enriched_track["TrackTitle"] = track_title(track)
        enriched_track["EnrichmentMatches"] = category_matches
        enriched_track["EnrichmentMatchCounts"] = {
            category: len(matches) for category, matches in category_matches.items()
        }
        enriched_tracks.append(enriched_track)

    summary = {
        "input_tracks_file": str(FILTERED_HIKES_FILE),
        "output_file": str(ENRICHED_TRACKS_FILE),
        "track_count": len(enriched_tracks),
        "raw_datasets": {
            category: {
                "count": len(info["items"]),
                "file": str(info["output_path"]),
                "eligible_track_count": info["eligible_track_count"],
            }
            for category, info in datasets.items()
        },
        "matched_totals": dict(sorted(totals.items())),
        "tracks_with_matches": dict(sorted(tracks_with_matches.items())),
    }

    save_json(ENRICHED_TRACKS_FILE, enriched_tracks)
    save_json(ENRICHMENT_SUMMARY_FILE, summary)

    print(f"Saved enriched tracks to {ENRICHED_TRACKS_FILE}")
    for category in ENRICHMENT_CONFIG:
        print(
            f"  {category}: {summary['matched_totals'].get(category, 0)} matches across "
            f"{summary['tracks_with_matches'].get(category, 0)} tracks"
        )


def main(refresh=False):
    ensure_data_dir()
    tracks = load_json(FILTERED_HIKES_FILE)
    datasets = fetch_enrichment_datasets(tracks, refresh=refresh)
    save_json(
        raw_output_path("enrichment_fetch_area.json"),
        {
            category: {
                "eligible_track_count": info["eligible_track_count"],
                "area": info["area"],
            }
            for category, info in datasets.items()
        },
    )
    enrich_tracks(tracks, datasets)


if __name__ == "__main__":
    main(refresh="--refresh" in sys.argv)
