import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.routing import (
    EvacuationRoutingRequest,
    EvacuationRoutingResponse,
    PrescriptionsResponse,
)
from app.services.routing_engine import routing_engine

logger = logging.getLogger("kumbhflow.api.routing")
router = APIRouter()


@router.post(
    "/evacuate",
    response_model=EvacuationRoutingResponse,
    summary="Compute dynamic multi-objective crowd evacuation routes",
    description=(
        "Calculates primary safest evacuation route and alternative detour routes, avoiding "
        "congested choke points, with proportional crowd split recommendations."
    ),
)
async def calculate_evacuation_routes(
    request: EvacuationRoutingRequest,
) -> EvacuationRoutingResponse:
    """Calculate safest evacuation path and detours via POST body."""
    try:
        return routing_engine.find_evacuation_routes(
            source_zone_id=request.source_zone_id,
            target_zone_id=request.target_zone_id,
            evacuee_count=request.evacuee_count,
            allow_emergency_corridors=request.allow_emergency_corridors,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error(f"Evacuation routing computation failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Routing error: {str(exc)}",
        )


@router.get(
    "/evacuate",
    response_model=EvacuationRoutingResponse,
    summary="Compute dynamic evacuation routes via GET query parameters",
    description="Convenient GET query variant to compute evacuation routes directly from URL query parameters.",
)
async def calculate_evacuation_routes_query(
    source_zone_id: str = Query(..., description="Origin zone requiring evacuation (e.g. GHAT_SANGAM_NOSE)"),
    target_zone_id: Optional[str] = Query(None, description="Optional safe haven zone ID (e.g. HOLDING_PARADE_GROUND)"),
    evacuee_count: int = Query(2000, ge=100, description="Estimated number of pilgrims to evacuate"),
    allow_emergency_corridors: bool = Query(True, description="Whether emergency spurs can be traversed"),
) -> EvacuationRoutingResponse:
    """Calculate safest evacuation path and detours via GET query params."""
    try:
        return routing_engine.find_evacuation_routes(
            source_zone_id=source_zone_id,
            target_zone_id=target_zone_id,
            evacuee_count=evacuee_count,
            allow_emergency_corridors=allow_emergency_corridors,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error(f"Evacuation routing query computation failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Routing error: {str(exc)}",
        )


@router.get(
    "/prescriptions",
    response_model=PrescriptionsResponse,
    summary="Get real-time crowd management prescriptions & tactical field orders",
    description=(
        "Analyzes live sensor telemetry, bottleneck density thresholds, and flow rates "
        "to generate actionable orders for ground police, gate commanders, and PA systems."
    ),
)
async def get_tactical_prescriptions() -> PrescriptionsResponse:
    """Generate tactical crowd control prescriptions from live state."""
    try:
        return await routing_engine.generate_prescriptions()
    except Exception as exc:
        logger.error(f"Error generating crowd prescriptions: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prescription generation error: {str(exc)}",
        )
