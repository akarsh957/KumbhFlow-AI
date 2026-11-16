from fastapi import APIRouter
from app.api.v1.spatial import router as spatial_router
from app.api.v1.telemetry import (
    router as telemetry_router,
    control_simulator,
    get_simulator_status,
)
from app.api.v1.prediction import router as prediction_router
from app.api.v1.routing import router as routing_router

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

__all__ = ["api_router"]


