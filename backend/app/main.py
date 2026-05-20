import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.activities import router as activities_router
from app.api.pois import router as pois_router
from app.api.routing import router as routing_router
from app.api.weather import router as weather_router
from app.db.session import AsyncSessionLocal
from app.services.routing.graph import build_and_load_graph

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Build routing graph in the background so startup doesn't block
    asyncio.create_task(_load_graph())
    yield


async def _load_graph():
    try:
        async with AsyncSessionLocal() as session:
            await build_and_load_graph(session)
    except Exception:
        logger.exception("Failed to build routing graph — routing will return 503 until resolved")


app = FastAPI(
    title="OpenDataHub Hiking Platform API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(activities_router, prefix="/v1")
app.include_router(pois_router, prefix="/v1")
app.include_router(weather_router, prefix="/v1")
app.include_router(routing_router, prefix="/v1")


@app.get("/v1/health")
async def health():
    from app.services.routing.graph import is_graph_loaded
    return {"status": "ok", "routing_graph_loaded": is_graph_loaded()}
