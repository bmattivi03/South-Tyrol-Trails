from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from geoalchemy2.functions import (
    ST_AsGeoJSON, ST_Simplify, ST_GeomFromText,
    ST_StartPoint, ST_X, ST_Y,
)
import json

from app.db.session import get_db
from app.db.models import Activity, POI, ActivityPOI

router = APIRouter(prefix="/activities", tags=["activities"])

_POI_CATEGORIES = ["gastronomy", "parks", "castles", "churches", "water_points", "accommodations"]


async def _fetch_poi_counts(db: AsyncSession, activity_ids: list[str]) -> dict[str, dict[str, int]]:
    """Return {activity_id: {category: count}} for the given activity IDs."""
    if not activity_ids:
        return {}
    stmt = (
        select(ActivityPOI.activity_id, POI.category, func.count().label("cnt"))
        .join(POI, POI.id == ActivityPOI.poi_id)
        .where(ActivityPOI.activity_id.in_(activity_ids))
        .group_by(ActivityPOI.activity_id, POI.category)
    )
    result = await db.execute(stmt)
    counts: dict[str, dict[str, int]] = {}
    for act_id, cat, cnt in result.all():
        counts.setdefault(act_id, {})[cat] = cnt
    return counts


def _activity_to_index(row: Activity, start_lat: float | None, start_lon: float | None, poi_counts: dict) -> dict:
    """Minimal payload for list responses."""
    return {
        "id": row.id,
        "kind": row.kind,
        "title": row.title,
        "length_km": row.length_km,
        "difficulty": row.difficulty,
        "elevation_gain": row.elevation_gain,
        "cities": row.cities or [],
        "tags": row.tags or [],
        "start_lat": start_lat,
        "start_lon": start_lon,
        "poi_counts": {cat: poi_counts.get(cat, 0) for cat in _POI_CATEGORIES},
    }


@router.get("/map-geojson")
async def map_geojson(
    kind: Optional[str] = "hiking",
    db: AsyncSession = Depends(get_db),
):
    """Return all activities as a GeoJSON FeatureCollection with simplified geometries.
    Used by the Mapbox map layer to render all trails at once.
    """
    stmt = select(
        Activity.id,
        Activity.title,
        Activity.length_km,
        Activity.cities,
        Activity.kind,
        ST_AsGeoJSON(ST_Simplify(Activity.geom, 0.0001)).label("geom_json"),
    )
    if kind:
        stmt = stmt.where(Activity.kind == kind)

    result = await db.execute(stmt)
    rows = result.all()

    features = []
    for row in rows:
        if not row.geom_json:
            continue
        features.append({
            "type": "Feature",
            "id": row.id,
            "properties": {
                "id": row.id,
                "title": row.title,
                "length_km": row.length_km,
                "cities": row.cities or [],
                "kind": row.kind,
            },
            "geometry": json.loads(row.geom_json),
        })

    return {"type": "FeatureCollection", "features": features}


@router.get("")
async def list_activities(
    kind: Optional[str] = None,
    city: Optional[str] = None,
    min_length: Optional[float] = Query(None, alias="minLength"),
    max_length: Optional[float] = Query(None, alias="maxLength"),
    bbox: Optional[str] = None,
    tag: Optional[str] = None,
    limit: int = Query(500, le=1500),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List activities with optional filters."""
    stmt = select(
        Activity,
        ST_Y(ST_StartPoint(Activity.geom)).label("start_lat"),
        ST_X(ST_StartPoint(Activity.geom)).label("start_lon"),
    )

    filters = []
    if kind:
        filters.append(Activity.kind == kind)
    if city:
        filters.append(Activity.cities.any(city))
    if min_length is not None:
        filters.append(Activity.length_km >= min_length)
    if max_length is not None:
        filters.append(Activity.length_km <= max_length)
    if tag:
        filters.append(Activity.tags.any(tag))
    if bbox:
        try:
            minlon, minlat, maxlon, maxlat = map(float, bbox.split(","))
            envelope = f"POLYGON(({minlon} {minlat},{maxlon} {minlat},{maxlon} {maxlat},{minlon} {maxlat},{minlon} {minlat}))"
            from geoalchemy2.functions import ST_Intersects
            filters.append(ST_Intersects(Activity.geom, ST_GeomFromText(envelope, 4326)))
        except ValueError:
            raise HTTPException(status_code=400, detail="bbox must be minLon,minLat,maxLon,maxLat")

    if filters:
        stmt = stmt.where(and_(*filters))

    stmt = stmt.order_by(Activity.length_km.desc().nullslast()).offset(offset).limit(limit)

    result = await db.execute(stmt)
    rows = result.all()

    activity_ids = [row.Activity.id for row in rows]
    poi_counts = await _fetch_poi_counts(db, activity_ids)

    return [
        _activity_to_index(
            row.Activity,
            start_lat=row.start_lat,
            start_lon=row.start_lon,
            poi_counts=poi_counts.get(row.Activity.id, {}),
        )
        for row in rows
    ]


@router.get("/{activity_id}")
async def get_activity(activity_id: str, db: AsyncSession = Depends(get_db)):
    """Full activity detail (no geometry — use /geometry for that)."""
    result = await db.execute(select(Activity).where(Activity.id == activity_id))
    activity = result.scalar_one_or_none()
    if activity is None:
        raise HTTPException(status_code=404, detail="Activity not found")

    # start point
    sp_stmt = select(
        ST_Y(ST_StartPoint(Activity.geom)).label("start_lat"),
        ST_X(ST_StartPoint(Activity.geom)).label("start_lon"),
    ).where(Activity.id == activity_id)
    sp_result = await db.execute(sp_stmt)
    sp = sp_result.one_or_none()

    poi_counts = await _fetch_poi_counts(db, [activity_id])
    return _activity_to_index(
        activity,
        start_lat=sp.start_lat if sp else None,
        start_lon=sp.start_lon if sp else None,
        poi_counts=poi_counts.get(activity_id, {}),
    )


@router.get("/{activity_id}/geometry")
async def get_activity_geometry(
    activity_id: str,
    precision: str = Query("simplified", regex="^(full|simplified)$"),
    db: AsyncSession = Depends(get_db),
):
    """Return activity as GeoJSON LineString."""
    geom_col = Activity.geom_simplified if precision == "simplified" else Activity.geom
    stmt = select(ST_AsGeoJSON(geom_col)).where(Activity.id == activity_id)
    result = await db.execute(stmt)
    geojson_str = result.scalar_one_or_none()
    if geojson_str is None:
        # If simplified is null fall back to full
        stmt = select(ST_AsGeoJSON(Activity.geom)).where(Activity.id == activity_id)
        result = await db.execute(stmt)
        geojson_str = result.scalar_one_or_none()
    if geojson_str is None:
        raise HTTPException(status_code=404, detail="Activity not found")
    return json.loads(geojson_str)


@router.get("/{activity_id}/pois")
async def get_activity_pois(
    activity_id: str,
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Return POIs along this activity."""
    exists = await db.execute(select(Activity.id).where(Activity.id == activity_id))
    if exists.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Activity not found")

    stmt = (
        select(POI, ActivityPOI.distance_m, ST_AsGeoJSON(POI.geom).label("geom_json"))
        .join(ActivityPOI, ActivityPOI.poi_id == POI.id)
        .where(ActivityPOI.activity_id == activity_id)
    )
    if category:
        stmt = stmt.where(POI.category == category)

    result = await db.execute(stmt)
    rows = result.all()

    return [
        {
            "id": row.POI.id,
            "category": row.POI.category,
            "title": row.POI.title,
            "distance_m": row.distance_m,
            "geometry": json.loads(row.geom_json) if row.geom_json else None,
            "tags": row.POI.tags or [],
            "contact": row.POI.contact,
        }
        for row in rows
    ]
