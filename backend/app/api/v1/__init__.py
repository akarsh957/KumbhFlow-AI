from fastapi import APIRouter
from app.api.v1.spatial import router as spatial_router
from app.api.v1.telemetry import (
    router as telemetry_router,
    control_simulator,
    get_simulator_status,
)
from app.api.v1.prediction import router as prediction_router
from app.api.v1.routing import (
    router as routing_router,
    calculate_dynamic_route,
    get_zone_density_forecasts,
    get_active_stampede_incidents,
)
from app.schemas.routing import (
    RouteCalculateResponse,
    Zones15mForecastResponse,
    ActiveIncidentsResponse,
)

api_router = APIRouter()
api_router.include_router(spatial_router, prefix="/spatial", tags=["Spatial Graph"])
api_router.include_router(telemetry_router, prefix="/telemetry", tags=["Crowd Telemetry & Simulator"])
api_router.include_router(prediction_router, prefix="/prediction", tags=["Predictive Early Warning"])
api_router.include_router(routing_router, prefix="/routing", tags=["Dynamic Routing & Prescriptions"])

# Route alias for /api/v1/simulator/control and /api/v1/simulator/status
simulator_router = APIRouter(prefix="/simulator", tags=["Simulator Engine"])
simulator_router.add_api_route("/control", control_simulator, methods=["POST"], response_model_exclude_none=True)
simulator_router.add_api_route("/status", get_simulator_status, methods=["GET"])
api_router.include_router(simulator_router)

# Direct Phase 3 API paths:
# POST /api/v1/route/calculate
# GET  /api/v1/predict/zones
# GET  /api/v1/incidents/active
api_router.add_api_route(
    "/route/calculate",
    calculate_dynamic_route,
    methods=["POST"],
    response_model=RouteCalculateResponse,
    tags=["Dynamic Routing Engine"],
    summary="Compute dynamic A* route (Pilgrim or Emergency)",
)
api_router.add_api_route(
    "/predict/zones",
    get_zone_density_forecasts,
    methods=["GET"],
    response_model=Zones15mForecastResponse,
    tags=["Predictive ML Forecasting"],
    summary="Get 15-minute predictive crowd density forecasts",
)
api_router.add_api_route(
    "/incidents/active",
    get_active_stampede_incidents,
    methods=["GET"],
    response_model=ActiveIncidentsResponse,
    tags=["Active Incidents & Playbooks"],
    summary="Get active crowd threshold breaches & operational playbooks",
)

__all__ = ["api_router"]



