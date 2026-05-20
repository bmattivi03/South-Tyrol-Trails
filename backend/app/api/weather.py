import os
import json
from fastapi import APIRouter, HTTPException, Query
import httpx
import redis.asyncio as aioredis

router = APIRouter(prefix="/weather", tags=["weather"])

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
ODH_WEATHER_URL = "https://tourism.api.opendatahub.com/v1/Weather"
CACHE_TTL = 600  # 10 minutes


async def _get_redis():
    return aioredis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)


@router.get("")
async def get_weather(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
):
    """Proxy NOI ODH Weather with Redis TTL cache."""
    cache_key = f"weather:{lat:.3f}:{lon:.3f}"

    r = await _get_redis()
    try:
        cached = await r.get(cache_key)
        if cached:
            return json.loads(cached)
    finally:
        await r.aclose()

    params = {"latitude": lat, "longitude": lon, "language": "en"}
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            response = await client.get(ODH_WEATHER_URL, params=params)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Weather API error: {exc}")

    r = await _get_redis()
    try:
        await r.setex(cache_key, CACHE_TTL, json.dumps(data))
    finally:
        await r.aclose()

    return data
