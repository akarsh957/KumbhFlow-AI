import json
import logging
from typing import Dict, Any, List
from fastapi import APIRouter, HTTPException, Query, Request, status
from sse_starlette.sse import EventSourceResponse

from app.schemas.telemetry import (
    BatchTelemetryIngestRequest,
    ZoneLiveState,
    LiveKumbhTelemetrySnapshot,
    SimulatorControlRequest,
    SimulatorStatusResponse,
    SimulationScenario,
)
from app.services.telemetry_service import telemetry_service
from app.services.crowd_simulator import crowd_simulator
from app.services.ml_forecaster import ml_forecaster

logger = logging.getLogger("kumbhflow.api.telemetry")
router = APIRouter()


@router.post(
    "/ingest",
    response_model=List[ZoneLiveState],
    summary="High-throughput batch telemetry ingestion",
    description="Ingests simultaneous crowd packets from YOLO CCTV, drone thermal cameras, or external sensors.",
)
async def ingest_batch_telemetry(
    request: BatchTelemetryIngestRequest,
) -> List[ZoneLiveState]:
    """
    Ingests telemetry batch:
    - Updates sub-second Redis hashes `zone:{id}:state`
    - Inserts into capped history `zone:{id}:history`
    - Updates NetworkX routing weights in memory within milliseconds
    - Broadcasts delta to active SSE streams and Redis pub/sub
    """
    try:
        updated_states = await telemetry_service.ingest_batch(request.payloads)
        return updated_states
    except Exception as exc:
        logger.error(f"Batch ingestion failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Telemetry ingest error: {str(exc)}",
        )


@router.get(
    "/live",
    response_model=LiveKumbhTelemetrySnapshot,
    summary="Get sub-second live system telemetry snapshot",
    description="Returns current headcount, density, risk classification, and corridor impedance weights from Redis in <15ms.",
)
async def get_live_telemetry() -> LiveKumbhTelemetrySnapshot:
    """Sub-15ms live crowd state lookup from Redis / in-memory cache."""
    return await telemetry_service.get_system_snapshot()


@router.get(
    "/history/{zone_id}",
    summary="Get sliding-window density history for a zone",
    description="Retrieves the last 30 ticks of crowd headcount and density for time-series inspection and ML features.",
)
async def get_zone_history(zone_id: str) -> List[Dict[str, Any]]:
    """Fetch capped 30-tick sliding window history for a zone."""
    history = await telemetry_service.get_zone_history(zone_id)
    return history


@router.get(
    "/stream",
    summary="Server-Sent Events (SSE) live telemetry stream",
    description="Real-time SSE event stream (text/event-stream) pushing live crowd density ticks and graph impedance weights directly to the frontend Command Center.",
)
async def stream_telemetry(request: Request) -> EventSourceResponse:
    """
    Server-Sent Events stream delivering live ticks:
    Format:
      event: tick
      data: {"type": "telemetry_tick", "timestamp": "...", "zones": [...], "corridors": [...]}
    """
    return EventSourceResponse(
        telemetry_service.subscribe_sse(request=request),
        media_type="text/event-stream",
        ping=15,  # Send keep-alive comment every 15s
    )


@router.post(
    "/simulator/control",
    response_model=SimulatorStatusResponse,
    summary="Crowd physics simulator control center",
    description="Start, pause, resume, reset, switch scenario modes, or inject sudden stampede crowd surges.",
)
async def control_simulator(
    request: SimulatorControlRequest,
) -> SimulatorStatusResponse:
    """Dispatches operational commands to the synthetic crowd engine."""
    action = request.action

    if action == "start":
        await crowd_simulator.start()
    elif action == "pause":
        await crowd_simulator.pause()
    elif action == "resume":
        await crowd_simulator.resume()
    elif action == "reset":
        crowd_simulator.reset()
        ml_forecaster.active_incidents.clear()
        await telemetry_service.ingest_batch(crowd_simulator.step())
    elif action == "inject_surge":
        if not request.surge_zone_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Must specify 'surge_zone_id' when action is 'inject_surge'",
            )
        crowd_simulator.inject_surge(
            zone_id=request.surge_zone_id,
            count=request.surge_count or 5000,
        )
        await telemetry_service.ingest_batch(crowd_simulator.step())
    elif action == "set_scenario":
        if not request.scenario:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Must specify 'scenario' when action is 'set_scenario'",
            )
        crowd_simulator.set_scenario(request.scenario)
        await telemetry_service.ingest_batch(crowd_simulator.step())

    # If scenario was specified in any start/resume/inject action, apply it too
    if request.scenario and action != "set_scenario":
        crowd_simulator.set_scenario(request.scenario)
        await telemetry_service.ingest_batch(crowd_simulator.step())

    return crowd_simulator.get_status()


@router.get(
    "/simulator/status",
    response_model=SimulatorStatusResponse,
    summary="Get current status of crowd physics simulator",
)
async def get_simulator_status() -> SimulatorStatusResponse:
    """Inspect current simulator state, active scenario, and bottlenecks."""
    return crowd_simulator.get_status()
