#!/usr/bin/env python3
"""
Converts 02-enrich-the-data/data/enriched_tracks.json into:
  - vercel-app/public/data/hikes-index.json
  - vercel-app/public/data/hikes-map.geojson
  - vercel-app/public/data/pois/{idx}.json
"""
import json
from pathlib import Path

from shapely import wkt

ROOT = Path(__file__).parent.parent.parent
SRC = ROOT / "02-enrich-the-data" / "data" / "enriched_tracks.json"
OUT_DIR = Path(__file__).parent.parent / "public" / "data"
POIS_DIR = OUT_DIR / "pois"

SIMPLIFY_TOLERANCE = 0.0008   # ~60m — reduces coords ~80% while keeping shape


def extract_title(track: dict) -> dict:
    """Return {it, en, de} title falling back across languages."""
    detail = track.get("Detail", {}) or {}
    title = {}
    for lang in ("it", "en", "de"):
        d = detail.get(lang) or {}
        t = d.get("Title") or track.get("TrackTitle") or track.get("Shortname") or ""
        title[lang] = t
    fallback = next((v for v in title.values() if v), "")
    for lang in title:
        if not title[lang]:
            title[lang] = fallback
    return title


def wkt_to_geojson_coords(geometry_str: str):
    """Parse WKT LINESTRING or MULTILINESTRING → [lon, lat] list."""
    geom = wkt.loads(geometry_str)
    simplified = geom.simplify(SIMPLIFY_TOLERANCE, preserve_topology=True)
    if simplified.geom_type == "LineString":
        return list(simplified.coords)
    elif simplified.geom_type == "MultiLineString":
        coords = []
        for line in simplified.geoms:
            coords.extend(list(line.coords))
        return coords
    return []


def compact_poi(poi: dict) -> dict:
    """Extract only the fields needed by the frontend."""
    contact_raw = poi.get("ContactInfos") or {}
    contact_lang = (
        contact_raw.get("it") or contact_raw.get("de") or contact_raw.get("en") or {}
    )
    return {
        "id": poi.get("Id", ""),
        "title": poi.get("Title") or poi.get("Shortname") or "",
        "lat": poi.get("Latitude"),
        "lon": poi.get("Longitude"),
        "distanceM": round(poi.get("DistanceToTrackMeters", 0), 1),
        "tags": poi.get("TagIds", [])[:4],
        "contact": {
            "address": contact_lang.get("Address"),
            "city": contact_lang.get("City"),
            "phone": contact_lang.get("Phonenumber"),
            "url": contact_lang.get("Url"),
        },
    }


def main():
    print(f"Reading {SRC} …")
    with open(SRC, encoding="utf-8") as f:
        tracks = json.load(f)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    POIS_DIR.mkdir(parents=True, exist_ok=True)

    hikes_index = []
    geojson_features = []

    CATEGORIES = ["gastronomy", "castles", "churches", "parks", "water_points", "accommodations"]

    for idx, track in enumerate(tracks):
        if idx % 100 == 0:
            print(f"  {idx}/{len(tracks)}")

        title = extract_title(track)
        length = round(track.get("RouteLengthKm", 0), 2)
        cities = [p["name"] for p in track.get("MatchedPlaces", [])]
        poi_counts = track.get("EnrichmentMatchCounts", {})
        start = track.get("Geo", {}).get("position", {}) or {}
        start_lat = start.get("Latitude")
        start_lon = start.get("Longitude")

        hikes_index.append({
            "idx": idx,
            "id": track.get("Id", ""),
            "title": title,
            "lengthKm": length,
            "cities": cities,
            "startLat": start_lat,
            "startLon": start_lon,
            "poiCounts": {cat: poi_counts.get(cat, 0) for cat in CATEGORIES},
        })

        track_geo = track.get("Geo", {}).get("track", {}) or {}
        geom_wkt = track_geo.get("Geometry", "")
        coords = []
        if geom_wkt:
            try:
                coords = wkt_to_geojson_coords(geom_wkt)
            except Exception as e:
                print(f"    WARNING: geometry parse failed for idx={idx}: {e}")

        if coords:
            geojson_features.append({
                "type": "Feature",
                "id": idx,
                "properties": {
                    "idx": idx,
                    "title": title.get("it") or title.get("en") or "",
                    "lengthKm": length,
                    "cities": cities,
                },
                "geometry": {"type": "LineString", "coordinates": coords},
            })

        matches = track.get("EnrichmentMatches", {}) or {}
        poi_set = {}
        for cat in CATEGORIES:
            pois = matches.get(cat, []) or []
            poi_set[cat] = [compact_poi(p) for p in pois]

        with open(POIS_DIR / f"{idx}.json", "w", encoding="utf-8") as f:
            json.dump(poi_set, f, ensure_ascii=False, separators=(",", ":"))

    with open(OUT_DIR / "hikes-index.json", "w", encoding="utf-8") as f:
        json.dump(hikes_index, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote hikes-index.json ({len(hikes_index)} entries)")

    geojson = {"type": "FeatureCollection", "features": geojson_features}
    with open(OUT_DIR / "hikes-map.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote hikes-map.geojson ({len(geojson_features)} features)")
    print(f"Wrote {len(tracks)} POI files to pois/")


if __name__ == "__main__":
    main()
