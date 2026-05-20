"""
Seed the database from the legacy enriched_tracks.json file.
Run once on first boot (or after dropping the DB) to populate the DB
without needing a full ODH fetch:

    python -m app.services.ingestion.seed_from_legacy
"""
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.models import Activity, POI, ActivityPOI

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://user:password@localhost:5433/opendatahub",
)

# Path to legacy data.
# In Docker the repo's legacy/ dir is mounted at /legacy.
# Locally it lives 5 levels above this file (repo root / legacy).
_docker_path = Path("/legacy/02-enrich-the-data/data/enriched_tracks.json")
_local_path = Path(__file__).parents[4] / "legacy" / "02-enrich-the-data" / "data" / "enriched_tracks.json"
ENRICHED_TRACKS = _docker_path if _docker_path.exists() else _local_path

_cycling_docker_path = Path("/legacy/02-enrich-the-data/data/spatialdata_cycling.json")
_cycling_local_path = Path(__file__).parents[4] / "legacy" / "02-enrich-the-data" / "data" / "spatialdata_cycling.json"
CYCLING_TRACKS = _cycling_docker_path if _cycling_docker_path.exists() else _cycling_local_path


def _wkt_to_ewkt(wkt: str, srid: int = 4326) -> str:
    return f"SRID={srid};{wkt}"


def _build_activity(track: dict) -> dict | None:
    """Convert a legacy track dict to an Activity insert dict."""
    geo = track.get("Geo") or {}
    track_geo = geo.get("track") or {}
    wkt = track_geo.get("Geometry")
    if not wkt:
        return None
    wkt_upper = wkt.strip().upper()
    if not wkt_upper.startswith("LINESTRING") and not wkt_upper.startswith("MULTILINESTRING"):
        return None

    detail = track.get("Detail") or {}
    title = {lang: v.get("Title", "") for lang, v in detail.items() if isinstance(v, dict)}
    if not title:
        title = {"de": track.get("TrackTitle") or track.get("Shortname") or ""}

    source_map = {
        "civis.geoserver": "civis.geoserver",
        "siat": "siat",
    }
    source_raw = (track.get("Source") or "").lower()
    source = source_map.get(source_raw, source_raw or "unknown")

    difficulty = None
    matched_places = track.get("MatchedPlaces") or []
    cities = [p if isinstance(p, str) else p.get("name", "") for p in matched_places]

    return {
        "id": track["Id"],
        "kind": "hiking",
        "source": source,
        "title": title,
        "description": None,
        "length_km": track.get("RouteLengthKm"),
        "difficulty": difficulty,
        "elevation_gain": None,
        "geom": _wkt_to_ewkt(wkt),
        "geom_simplified": None,
        "cities": cities or None,
        "tags": track.get("TagIds") or None,
        "raw": None,
        "fetched_at": datetime.now(timezone.utc),
    }


def _build_pois(track: dict) -> list[tuple[dict, float]]:
    """Return list of (poi_dict, distance_m) tuples from enrichment matches."""
    matches = track.get("EnrichmentMatches") or {}
    pois = []
    seen_ids = set()
    for category, items in matches.items():
        for item in (items or []):
            poi_id = item.get("Id")
            if not poi_id or poi_id in seen_ids:
                continue
            lat = item.get("Latitude")
            lon = item.get("Longitude")
            if lat is None or lon is None:
                continue
            seen_ids.add(poi_id)
            title_raw = item.get("Title")
            if isinstance(title_raw, str):
                title = {"de": title_raw}
            elif isinstance(title_raw, dict):
                title = title_raw
            else:
                title = {}

            # Extract contact from ContactInfos (pick first available language)
            contact_info = None
            contact_infos = item.get("ContactInfos") or {}
            for lang_data in contact_infos.values():
                if isinstance(lang_data, dict):
                    contact_info = {
                        "address": lang_data.get("Address") or None,
                        "city": lang_data.get("City") or None,
                        "phone": lang_data.get("Phonenumber") or None,
                        "url": lang_data.get("Url") or None,
                    }
                    break

            pois.append((
                {
                    "id": poi_id,
                    "category": category,
                    "title": title,
                    "geom": f"SRID=4326;POINT({lon} {lat})",
                    "tags": item.get("TagIds") or None,
                    "contact": contact_info,
                    "raw": None,
                    "fetched_at": datetime.now(timezone.utc),
                },
                float(item.get("DistanceToTrackMeters", 0)),
            ))
    return pois


def _build_cycling_activity(item: dict) -> dict | None:
    """Convert a raw ODH SpatialData cycling item to an Activity insert dict."""
    geo = item.get("Geo") or {}
    track_geo = geo.get("track") or {}
    wkt = track_geo.get("Geometry")
    if not wkt:
        return None
    wkt_upper = wkt.strip().upper()
    if not wkt_upper.startswith("LINESTRING") and not wkt_upper.startswith("MULTILINESTRING"):
        return None

    # Title: try Detail then Shortname
    detail = item.get("Detail") or {}
    title: dict[str, str] = {}
    for lang in ("it", "de", "en"):
        t = (detail.get(lang) or {}).get("Title", "")
        if t:
            title[lang] = t
    if not title:
        title = {"de": item.get("Shortname") or item.get("Id") or ""}

    matched_places = item.get("MatchedPlaces") or []
    cities = [p if isinstance(p, str) else p.get("name", "") for p in matched_places]

    return {
        "id": item["Id"],
        "kind": "cycling",
        "source": (item.get("Source") or "unknown").lower(),
        "title": title,
        "description": None,
        "length_km": item.get("RouteLengthKm"),
        "difficulty": None,
        "elevation_gain": None,
        "geom": _wkt_to_ewkt(wkt),
        "geom_simplified": None,
        "cities": cities or None,
        "tags": item.get("TagIds") or None,
        "raw": None,
        "fetched_at": datetime.now(timezone.utc),
    }


async def seed(batch_size: int = 50):
    print(f"Loading {ENRICHED_TRACKS} …")
    with open(ENRICHED_TRACKS) as f:
        tracks = json.load(f)
    print(f"  {len(tracks)} tracks found")

    cycling_tracks: list[dict] = []
    if CYCLING_TRACKS.exists():
        print(f"Loading {CYCLING_TRACKS} …")
        with open(CYCLING_TRACKS) as f:
            cycling_tracks = json.load(f)
        print(f"  {len(cycling_tracks)} cycling routes found")
    else:
        print(f"  (no cycling file at {CYCLING_TRACKS}, skipping)")

    engine = create_async_engine(DATABASE_URL, echo=False)
    Session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    activity_count = 0
    poi_count = 0
    link_count = 0
    skip_count = 0

    async with Session() as session:
        for i in range(0, len(tracks), batch_size):
            batch = tracks[i : i + batch_size]

            activity_rows = []
            poi_rows = []
            link_rows = []
            poi_seen: set[str] = set()

            for track in batch:
                activity = _build_activity(track)
                if activity is None:
                    skip_count += 1
                    continue
                activity_rows.append(activity)

                for poi_dict, distance_m in _build_pois(track):
                    poi_id = poi_dict["id"]
                    if poi_id not in poi_seen:
                        poi_seen.add(poi_id)
                        poi_rows.append(poi_dict)
                    link_rows.append({
                        "activity_id": activity["id"],
                        "poi_id": poi_id,
                        "distance_m": distance_m,
                    })

            if activity_rows:
                stmt = pg_insert(Activity).values(activity_rows)
                stmt = stmt.on_conflict_do_nothing(index_elements=["id"])
                await session.execute(stmt)
                activity_count += len(activity_rows)

            if poi_rows:
                stmt = pg_insert(POI).values(poi_rows)
                stmt = stmt.on_conflict_do_nothing(index_elements=["id"])
                await session.execute(stmt)
                poi_count += len(poi_rows)

            if link_rows:
                stmt = pg_insert(ActivityPOI).values(link_rows)
                stmt = stmt.on_conflict_do_nothing(index_elements=["activity_id", "poi_id"])
                await session.execute(stmt)
                link_count += len(link_rows)

            await session.commit()
            print(f"  Seeded batch {i // batch_size + 1}/{(len(tracks) + batch_size - 1) // batch_size}")

        # ── Cycling routes ──────────────────────────────────────────
        cycling_activity_count = 0
        cycling_skip_count = 0
        for i in range(0, len(cycling_tracks), batch_size):
            batch = cycling_tracks[i : i + batch_size]
            activity_rows = []
            for item in batch:
                activity = _build_cycling_activity(item)
                if activity is None:
                    cycling_skip_count += 1
                    continue
                activity_rows.append(activity)

            if activity_rows:
                stmt = pg_insert(Activity).values(activity_rows)
                stmt = stmt.on_conflict_do_nothing(index_elements=["id"])
                await session.execute(stmt)
                cycling_activity_count += len(activity_rows)

            await session.commit()
            print(f"  Cycling batch {i // batch_size + 1}/{(len(cycling_tracks) + batch_size - 1) // batch_size}")

    await engine.dispose()

    print(f"\nDone:")
    print(f"  Activities inserted: {activity_count}")
    print(f"  POIs inserted:       {poi_count}")
    print(f"  Activity-POI links:  {link_count}")
    print(f"  Tracks skipped (no geometry): {skip_count}")
    print(f"  Cycling activities inserted: {cycling_activity_count}")
    print(f"  Cycling tracks skipped:      {cycling_skip_count}")


if __name__ == "__main__":
    asyncio.run(seed())
