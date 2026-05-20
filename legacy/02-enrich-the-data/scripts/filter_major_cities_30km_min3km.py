from collections import Counter

from common import (
    FILTER_SUMMARY_FILE,
    FILTERED_HIKES_FILE,
    INPUT_HIKES_FILE,
    MIN_ROUTE_LENGTH_KM,
    TARGET_PLACES,
    ensure_data_dir,
    load_json,
    nearby_place_matches,
    route_length_km,
    save_json,
)


def main():
    ensure_data_dir()
    hikes = load_json(INPUT_HIKES_FILE)

    filtered = []
    source_counts = Counter()

    for item in hikes:
        if "hiking" not in (item.get("TagIds") or []):
            continue

        position = (item.get("Geo") or {}).get("position") or {}
        lat = position.get("Latitude")
        lon = position.get("Longitude")
        if lat is None or lon is None:
            continue

        place_matches = nearby_place_matches(lat, lon)
        if not place_matches:
            continue

        geometry_text = ((item.get("Geo") or {}).get("track") or {}).get("Geometry")
        if not geometry_text:
            continue

        length_km = route_length_km(geometry_text)
        if length_km is None or length_km < MIN_ROUTE_LENGTH_KM:
            continue

        enriched_item = dict(item)
        enriched_item["RouteLengthKm"] = round(length_km, 2)
        enriched_item["MatchedPlaces"] = place_matches
        filtered.append(enriched_item)

        source = item.get("Source") or "unknown"
        source_counts[source] += 1

    summary = {
        "input_file": str(INPUT_HIKES_FILE),
        "output_file": str(FILTERED_HIKES_FILE),
        "filters": {
            "tag": "hiking",
            "city_radius_km": 30,
            "minimum_route_length_km": MIN_ROUTE_LENGTH_KM,
        },
        "target_places": TARGET_PLACES,
        "counts": {
            "filtered_tracks": len(filtered),
            "by_source": dict(sorted(source_counts.items())),
        },
    }

    save_json(FILTERED_HIKES_FILE, filtered)
    save_json(FILTER_SUMMARY_FILE, summary)

    print(f"Saved {len(filtered)} tracks to {FILTERED_HIKES_FILE}")
    print(f"Minimum route length: {MIN_ROUTE_LENGTH_KM:.1f} km")
    print("Target places used:")
    for place in TARGET_PLACES:
        print(f"  - {place['name']} at {place['lat']:.5f}, {place['lon']:.5f}")


if __name__ == "__main__":
    main()
