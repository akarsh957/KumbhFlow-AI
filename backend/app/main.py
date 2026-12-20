import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any, Union

from fastapi import FastAPI, status, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from app.core.config import settings
from app.core.database import engine, check_database_health, AsyncSessionLocal
from app.models.spatial import Zone, Corridor
from app.services.graph_service import graph_service
from app.services.telemetry_service import telemetry_service
from app.services.crowd_simulator import crowd_simulator
from app.api.v1 import api_router

# Configure Structured Logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("kumbhflow.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager for startup initialization and graceful shutdown.
    """
    logger.info(f"Starting {settings.APP_NAME} in [{settings.APP_ENV}] mode...")

    # 1. Connect Redis & warm up zone metadata
    await telemetry_service.connect_redis()
    await telemetry_service.warm_up_zone_metadata()

    # 2. Check Database and PostGIS status
    health = await check_database_health()
    if health["status"] == "healthy":
        logger.info(
            f"Database Connected: PostgreSQL with PostGIS ({health.get('postgis_version')}), "
            f"Latency: {health.get('latency_ms')} ms"
        )
        # 3. Warm up in-memory NetworkX spatial graph
        try:
            async with AsyncSessionLocal() as session:
                res_z = await session.execute(select(Zone))
                zones = list(res_z.scalars().all())
                res_c = await session.execute(select(Corridor))
                corridors = list(res_c.scalars().all())

                if zones and corridors:
                    graph_service.build_graph_from_entities(zones, corridors)
                    logger.info(
                        f"In-memory graph pre-warmed: {len(zones)} zones, {len(corridors)} corridors."
                    )
                else:
                    logger.info("Database empty. Run '/api/v1/spatial/seed' to populate Kumbh Mela graph.")
        except Exception as warmup_err:
            logger.debug(f"Graph pre-warm skipped: {warmup_err}")
    else:
        logger.info(
            "Operating in standalone mode with Prayagraj Sangam spatial dataset (PostgreSQL offline)."
        )

    # 4. Start Background Tasks: Cold Storage Periodic Flush (60s) & Live Physics Simulator (3s)
    await telemetry_service.start_background_flush(interval_seconds=60)
    await crowd_simulator.start()
    logger.info("Background crowd simulator and cold storage flush workers active.")

    yield

    # Clean shutdown
    logger.info("Shutting down KumbhFlow AI backend...")
    await crowd_simulator.pause()
    await telemetry_service.close_redis()
    await engine.dispose()
    logger.info("Shutdown complete.")


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description=(
        "Real-Time Crowd Safety, Stampede Prevention, and Dynamic Spatial Graph Routing "
        "Platform for Massive Gatherings (Prayagraj Kumbh Mela Sangam)."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS Configuration for Leaflet.js Frontend / Dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_code_cache(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path in ("/", "/dashboard") or path.startswith("/static/js/") or path.startswith("/static/css/"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

# Mount Static Assets Directory for Leaflet.js Frontend
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Register API Version 1 Routers
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
async def favicon_view():
    """Serves the KumbhFlow platform favicon."""
    favicon_path = os.path.join(os.path.dirname(__file__), "static", "favicon.svg")
    if os.path.exists(favicon_path):
        return FileResponse(favicon_path, media_type="image/svg+xml")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.api_route("/dashboard", methods=["GET", "HEAD"], summary="KumbhFlow AI Real-Time Command Center", response_model=None)
async def dashboard_view():
    """Serves the real-time interactive Leaflet.js Command Center Dashboard."""
    index_file = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file, media_type="text/html")
    return HTMLResponse("<h1>KumbhFlow Command Center</h1><p>Dashboard static files not found.</p>")


@app.api_route("/", methods=["GET", "HEAD"], summary="Root Health & Identity", response_model=None)
async def root_identity(request: Request) -> Union[Dict[str, Any], FileResponse]:
    """
    Returns application name, version, and documentation links.
    If requested by a web browser (Accept: text/html), serves the Tactical Command Center Dashboard.
    """
    accept_header = request.headers.get("accept", "")
    index_file = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if "text/html" in accept_header and os.path.exists(index_file):
        return FileResponse(index_file, media_type="text/html")

    return {
        "platform": settings.APP_NAME,
        "version": "2.0.0",
        "description": "Spatial Graph Modeling & Real-Time Stampede Prevention Platform",
        "mela_location": "Prayagraj Sangam Confluence (WGS84 EPSG:4326)",
        "dashboard_url": "/dashboard",
        "docs_url": "/docs",
        "endpoints": {
            "dashboard": "/dashboard",
            "health": "/health",
            "zones_geojson": f"{settings.API_V1_PREFIX}/spatial/zones",
            "corridors_geojson": f"{settings.API_V1_PREFIX}/spatial/corridors",
            "overview": f"{settings.API_V1_PREFIX}/spatial/overview",
            "route": f"{settings.API_V1_PREFIX}/spatial/route",
            "seed": f"{settings.API_V1_PREFIX}/spatial/seed",
            "telemetry_live": f"{settings.API_V1_PREFIX}/telemetry/live",
            "telemetry_stream_sse": f"{settings.API_V1_PREFIX}/telemetry/stream",
            "telemetry_ingest": f"{settings.API_V1_PREFIX}/telemetry/ingest",
            "simulator_control": f"{settings.API_V1_PREFIX}/telemetry/simulator/control",
            "simulator_status": f"{settings.API_V1_PREFIX}/telemetry/simulator/status",
            "prediction_forecast": f"{settings.API_V1_PREFIX}/prediction/forecast",
            "prediction_alerts": f"{settings.API_V1_PREFIX}/prediction/alerts",
            "predict_zones": f"{settings.API_V1_PREFIX}/predict/zones",
            "routing_evacuate": f"{settings.API_V1_PREFIX}/routing/evacuate",
            "routing_prescriptions": f"{settings.API_V1_PREFIX}/routing/prescriptions",
            "route_calculate": f"{settings.API_V1_PREFIX}/route/calculate",
            "incidents_active": f"{settings.API_V1_PREFIX}/incidents/active",
        },

    }


@app.get("/health", summary="System Health, Redis & PostGIS Check")
@app.get("/api/v1/health", summary="API v1 System Health, Redis & PostGIS Check", tags=["Health"])
async def health_check() -> JSONResponse:
    """
    Comprehensive health check verifying PostgreSQL/PostGIS, Redis cache mode,
    simulator status, and NetworkX graph readiness.
    """
    db_health = await check_database_health()
    graph_summary = graph_service.get_summary()

    is_db_healthy = bool(db_health.get("database_connected") and db_health.get("postgis_enabled"))
    is_graph_ready = graph_summary.get("status") == "ready"
    overall_status = "healthy" if (is_db_healthy and telemetry_service.redis_available) else "degraded"

    payload = {
        "status": overall_status,
        "mode": "production" if is_db_healthy else "standalone",
        "database": db_health,
        "redis": {
            "connected": telemetry_service.redis_available,
            "mode": "redis" if telemetry_service.redis_available else "in_memory_fallback",
        },
        "simulator": {
            "running": crowd_simulator.is_running,
            "scenario": crowd_simulator.scenario.value,
            "tick_interval_sec": crowd_simulator.tick_interval_sec,
        },
        "spatial_graph": graph_summary,
    }

    # Return 200 when graph & standalone simulation are operational, 503 only if graph uninitialized
    status_code = status.HTTP_200_OK if is_graph_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=status_code, content=payload)
