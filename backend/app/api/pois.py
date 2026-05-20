from typing import Optional
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from geoalchemy2.functions import ST_AsGeoJSON, ST_Intersects, ST_GeomFromText

from app.db.session import get_db
from app.db.models import POI

router = APIRouter(prefix="/pois", tags=["pois"])


@router.get("")
async def list_pois(
    bbox: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = Query(200, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """Spatial POI search by bbox and/or category."""
    stmt = select(POI)
    filters = []

    if category:
        filters.append(POI.category == category)
    if bbox:
        try:
            minlon, minlat, maxlon, maxlat = map(float, bbox.split(","))
            envelope = f"POLYGON(({minlon} {minlat},{maxlon} {minlat},{maxlon} {maxlat},{minlon} {maxlat},{minlon} {minlat}))"
            filters.append(ST_Intersects(POI.geom, ST_GeomFromText(envelope, 4326)))
        except ValueError:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="bbox must be minLon,minLat,maxLon,maxLat")

    if filters:
        stmt = stmt.where(and_(*filters))

    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    rows = result.scalars().all()

    poi_list = []
    for poi in rows:
        geom_stmt = select(ST_AsGeoJSON(POI.geom)).where(POI.id == poi.id)
        geom_result = await db.execute(geom_stmt)
        geom_str = geom_result.scalar_one_or_none()
        poi_list.append({
            "id": poi.id,
            "category": poi.category,
            "title": poi.title,
            "geometry": json.loads(geom_str) if geom_str else None,
            "tags": poi.tags or [],
            "contact": poi.contact,
        })

    return poi_list
