"""
Fetch cycling routes from ODH SpatialData, filter to South Tyrol, save to JSON.
Run from the scripts/ directory:
    python fetch_cycling.py
"""
import json
import sys
import time
from pathlib import Path

import requests

# Allow importing common.py from the same directory
sys.path.insert(0, str(Path(__file__).parent))

from common import (
    DATA_DIR,
    MIN_ROUTE_LENGTH_KM,
    TARGET_PLACES,
    ensure_data_dir,
    haversine_km,
    route_length_km,
    save_json,
)

ODH_BASE = "https://tourism.api.opendatahub.com/v1"
PAGE_SIZE = 100
OUTPUT_FILE = DATA_DIR / "spatialdata_cycling.json"


def fetch_all_cycling() -> list[dict]:
    """Paginate through all ODH cycling SpatialData entries."""
    page = 1
    results = []
    while True:
        url = f"{ODH_BASE}/SpatialData"
        params = {
            "type": "cycling",
            "pagenumber": page,
            "pagesize": PAGE_SIZE,
        }
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("Items") or []
        results.extend(items)
        total_pages = data.get("TotalPages", 1)
        print(f"  Page {page}/{total_pages} — {len(results)} so far", end="\r")
        if page >= total_pages:
            break
        page += 1
        time.sleep(0.1)  # be gentle with the API
    print()
    return results


def is_near_south_tyrol(item: dict) -> tuple[bool, list[dict]]:
    """Return (passes_filter, matched_places) for an ODH item."""
    position = (item.get("Geo") or {}).get("position") or {}
    lat = position.get("Latitude")
    lon = position.get("Longitude")
    if lat is None or lon is None:
        return False, []

    matches = []
    for place in TARGET_PLACES:
        dist = haversine_km(lat, lon, place["lat"], place["lon"])
        if dist <= 30:
            matches.append({"name": place["name"], "distance_km": round(dist, 2)})
    matches.sort(key=lambda p: p["distance_km"])
    return bool(matches), matches


def main():
    ensure_data_dir()
    print("Fetching cycling routes from ODH…")
    all_items = fetch_all_cycling()
    print(f"Total fetched: {len(all_items)}")

    filtered = []
    skipped_no_position = 0
    skipped_not_nearby = 0
    skipped_no_geom = 0
    skipped_too_short = 0

    for item in all_items:
        nearby, matched_places = is_near_south_tyrol(item)
        if not nearby:
            skipped_not_nearby += 1
            continue

        geom_text = ((item.get("Geo") or {}).get("track") or {}).get("Geometry")
        if not geom_text:
            skipped_no_geom += 1
            continue

        length_km = route_length_km(geom_text)
        if length_km is None or length_km < MIN_ROUTE_LENGTH_KM:
            skipped_too_short += 1
            continue

        enriched = dict(item)
        enriched["RouteLengthKm"] = round(length_km, 2)
        enriched["MatchedPlaces"] = matched_places
        filtered.append(enriched)

    save_json(OUTPUT_FILE, filtered)

    print(f"\nResults:")
    print(f"  Kept:              {len(filtered)}")
    print(f"  Skipped (far):     {skipped_not_nearby}")
    print(f"  Skipped (no geom): {skipped_no_geom}")
    print(f"  Skipped (short):   {skipped_too_short}")
    print(f"  Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
