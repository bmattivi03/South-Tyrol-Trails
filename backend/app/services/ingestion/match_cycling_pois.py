"""
Match existing POIs to cycling routes via PostGIS spatial proximity.
Uses the same distance thresholds as the hiking enrichment:
  - gastronomy:    800 m
  - churches, water_points: 300 m
  - parks, castles, accommodations: 500 m

Run standalone:
    python -m app.services.ingestion.match_cycling_pois
"""
import asyncio
import os

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://user:password@localhost:5433/opendatahub",
)

MATCH_SQL = """
INSERT INTO activity_poi (activity_id, poi_id, distance_m)
SELECT
    a.id   AS activity_id,
    p.id   AS poi_id,
    ST_Distance(a.geom::geography, p.geom::geography) AS distance_m
FROM activity a
JOIN poi p ON (
    (p.category = 'gastronomy'
        AND ST_DWithin(a.geom::geography, p.geom::geography, 800))
    OR (p.category IN ('churches', 'water_points')
        AND ST_DWithin(a.geom::geography, p.geom::geography, 300))
    OR (p.category IN ('parks', 'castles', 'accommodations')
        AND ST_DWithin(a.geom::geography, p.geom::geography, 500))
)
WHERE a.kind = 'cycling'
ON CONFLICT (activity_id, poi_id) DO NOTHING
"""


async def match(db: AsyncSession) -> int:
    result = await db.execute(text(MATCH_SQL))
    await db.commit()
    return result.rowcount


async def main():
    engine = create_async_engine(DATABASE_URL, echo=False)
    Session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    print("Matching POIs to cycling routes …")
    async with Session() as session:
        rows = await match(session)
    await engine.dispose()
    print(f"Done — {rows} activity_poi rows inserted for cycling routes.")


if __name__ == "__main__":
    asyncio.run(main())
