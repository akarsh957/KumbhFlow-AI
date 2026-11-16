import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.prediction import (
    SystemPredictionSummary,
    ZoneRiskForecast,
    StampedeEarlyWarningAlert,
    AlertSeverity,
)
from app.services.prediction_engine import prediction_engine
from app.services.telemetry_service import telemetry_service

logger = logging.getLogger("kumbhflow.api.prediction")
router = APIRouter()


@router.get(
    "/forecast",
    response_model=SystemPredictionSummary,
    summary="Get multi-horizon system-wide crowd surge & stampede forecasts",
    description="Computes predictive density momentum, Greenshields velocity decay, and T+5, T+15, T+30 stampede probabilities across all zones.",
)
async def get_system_forecasts() -> SystemPredictionSummary:
    """Fetch predictive forecasts and active early warning alerts across the complex."""
    try:
        return await prediction_engine.get_system_predictions()
    except Exception as exc:
        logger.error(f"Error computing system prediction summary: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction error: {str(exc)}",
        )


@router.get(
    "/forecast/{zone_id}",
    response_model=ZoneRiskForecast,
    summary="Get multi-horizon risk forecast for a specific sector",
    description="Returns T+5, T+15, and T+30 lookahead forecasts, density momentum (dρ/dt), and time-to-stampede for a single zone.",
)
async def get_zone_forecast(
    zone_id: str,
) -> ZoneRiskForecast:
    """Retrieve predictive forecast for an individual zone."""
    live_states = await telemetry_service.get_live_states()
    state = live_states.get(zone_id)
    if not state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found in active telemetry state.",
        )

    history = await telemetry_service.get_zone_history(zone_id)
    try:
        return prediction_engine.forecast_zone(state, history)
    except Exception as exc:
        logger.error(f"Error computing forecast for zone {zone_id}: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Zone forecast error: {str(exc)}",
        )


@router.get(
    "/alerts",
    response_model=List[StampedeEarlyWarningAlert],
    summary="Get active early-warning stampede and surge alerts",
    description="Returns proactive safety alerts triggered before physical crowd crushes occur.",
)
async def get_active_alerts(
    min_severity: Optional[AlertSeverity] = Query(
        None,
        description="Filter alerts by minimum severity (INFO, WARNING, HIGH_RISK, CRITICAL_EVACUATION)",
    ),
) -> List[StampedeEarlyWarningAlert]:
    """Retrieve proactive safety alerts across all sectors."""
    system_summary = await prediction_engine.get_system_predictions()
    alerts = system_summary.active_alerts

    if min_severity:
        severity_ranks = {
            AlertSeverity.INFO: 1,
            AlertSeverity.WARNING: 2,
            AlertSeverity.HIGH_RISK: 3,
            AlertSeverity.CRITICAL_EVACUATION: 4,
        }
        min_rank = severity_ranks.get(min_severity, 1)
        alerts = [a for a in alerts if severity_ranks.get(a.severity, 1) >= min_rank]

    return alerts
