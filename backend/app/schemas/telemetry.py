import enum
from datetime import datetime
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator

from app.models.spatial import ZoneType, RiskStatus


class SensorSourceType(str, enum.Enum):
    """Origin sensor technology feeding telemetry into the platform."""
    CCTV_YOLO = "CCTV_YOLO"
    DRONE_THERMAL = "DRONE_THERMAL"
    CELL_TOWER_PING = "CELL_TOWER_PING"
    SIMULATOR = "SIMULATOR"


class SimulationScenario(str, enum.Enum):
    """Operational scenario modes supported by the crowd physics simulator."""
    NORMAL_FLOW = "NORMAL_FLOW"
    SHAHI_SNAN_SURGE = "SHAHI_SNAN_SURGE"
    PONTOON_BRIDGE_BLOCKAGE = "PONTOON_BRIDGE_BLOCKAGE"
    EMERGENCY_EVACUATION = "EMERGENCY_EVACUATION"


# -----------------------------------------------------------------------------
# 1. Telemetry Ingest Contracts
# -----------------------------------------------------------------------------

class ZoneTelemetryPayload(BaseModel):
    """
    Sub-second ingestion packet emitted per zone by edge vision/thermal sensors
    or the synthetic physics engine.
    """
    model_config = ConfigDict(extra="ignore")

    zone_id: str = Field(..., description="Target Zone ID (e.g. GHAT_SANGAM_NOSE)")
    headcount: int = Field(..., ge=0, description="Instantaneous detected crowd count")
    inflow_per_min: int = Field(0, ge=0, description="Estimated incoming crowd rate per minute")
    outflow_per_min: int = Field(0, ge=0, description="Estimated outgoing crowd rate per minute")
    avg_walking_speed_mps: float = Field(
        1.2,
        ge=0.0,
        le=3.0,
        description="Average pedestrian velocity in meters/sec (normal ~1.2 m/s, crush <0.3 m/s)",
    )
    source_sensor_type: SensorSourceType = Field(
        SensorSourceType.SIMULATOR,
        description="Sensor type originating this metric",
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Telemetry timestamp (UTC)",
    )


class BatchTelemetryIngestRequest(BaseModel):
    """Multi-sector batch telemetry ingestion request."""
    payloads: List[ZoneTelemetryPayload] = Field(
        ...,
        min_length=1,
        description="List of zone telemetry items collected simultaneously",
    )
    ingest_timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Batch receive timestamp (UTC)",
    )


# -----------------------------------------------------------------------------
# 2. Live Computed Zone & Corridor States
# -----------------------------------------------------------------------------

class ZoneLiveState(BaseModel):
    """
    Computed live spatial telemetry state returned to the Next.js Command Center
    and real-time graph routing engine.
    """
    model_config = ConfigDict(from_attributes=True)

    zone_id: str
    name: str
    zone_type: ZoneType
    headcount: int
    inflow_per_min: int
    outflow_per_min: int
    net_flow_rate: int = Field(..., description="inflow_per_min - outflow_per_min")
    avg_walking_speed_mps: float
    density_psm: float = Field(..., description="Persons per square meter (headcount / area)")
    capacity_utilization_pct: float = Field(..., description="(headcount / safe_capacity) * 100")
    safe_capacity: int
    critical_capacity: int
    time_to_critical_mins: Optional[float] = Field(
        None,
        description="Estimated minutes until 4.0 p/m^2 threshold under current net inflow; None if draining",
    )
    risk_status: RiskStatus = Field(
        RiskStatus.GREEN,
        description="GREEN (<2.0 p/m2), AMBER (2.0 - 3.99 p/m2), RED (>=4.0 p/m2)",
    )
    last_updated: datetime

    @classmethod
    def compute_from_raw(
        cls,
        payload: ZoneTelemetryPayload,
        name: str,
        zone_type: ZoneType,
        area_sq_meters: float,
        safe_capacity: int,
        critical_capacity: int,
    ) -> "ZoneLiveState":
        """
        Pure calculation factory computing crowd density, risk classification,
        and time-to-critical stampede threshold.
        """
        density = round(payload.headcount / max(1.0, area_sq_meters), 3)
        utilization = round((payload.headcount / max(1, safe_capacity)) * 100.0, 1)
        net_flow = payload.inflow_per_min - payload.outflow_per_min

        # Risk level determination
        if density >= 4.0:
            risk = RiskStatus.RED
        elif density >= 2.0:
            risk = RiskStatus.AMBER
        else:
            risk = RiskStatus.GREEN

        # Time to critical threshold (at 4.0 p/m^2)
        time_to_crit = None
        if net_flow > 0:
            critical_headcount = critical_capacity
            remaining_headroom = critical_headcount - payload.headcount
            if remaining_headroom > 0:
                time_to_crit = round(remaining_headroom / net_flow, 1)
            else:
                time_to_crit = 0.0  # Already at or exceeding critical threshold

        return cls(
            zone_id=payload.zone_id,
            name=name,
            zone_type=zone_type,
            headcount=payload.headcount,
            inflow_per_min=payload.inflow_per_min,
            outflow_per_min=payload.outflow_per_min,
            net_flow_rate=net_flow,
            avg_walking_speed_mps=round(payload.avg_walking_speed_mps, 2),
            density_psm=density,
            capacity_utilization_pct=utilization,
            safe_capacity=safe_capacity,
            critical_capacity=critical_capacity,
            time_to_critical_mins=time_to_crit,
            risk_status=risk,
            last_updated=payload.timestamp,
        )


class LiveCorridorState(BaseModel):
    """Live flow and dynamic routing weight of a corridor."""
    corridor_id: str
    name: str
    source_zone_id: str
    target_zone_id: str
    length_meters: float
    width_meters: float
    max_flow_per_min: int
    current_flow_per_min: int
    current_weight: float
    is_emergency: bool
    is_blocked: bool = False


class LiveKumbhTelemetrySnapshot(BaseModel):
    """Complete system snapshot returned in under 15ms from Redis."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    active_scenario: SimulationScenario = SimulationScenario.NORMAL_FLOW
    total_pilgrims: int = 0
    overall_risk: RiskStatus = RiskStatus.GREEN
    zones: Dict[str, ZoneLiveState]
    corridors: List[LiveCorridorState]


# -----------------------------------------------------------------------------
# 3. Simulator Control Contracts
# -----------------------------------------------------------------------------

class SimulatorControlRequest(BaseModel):
    """Control actions dispatched from the Command Center."""
    action: Literal["start", "pause", "resume", "reset", "inject_surge", "set_scenario"] = Field(
        ...,
        description="Command action for the crowd physics engine",
    )
    scenario: Optional[SimulationScenario] = Field(
        None,
        description="Scenario to switch to (e.g. SHAHI_SNAN_SURGE, PONTOON_BRIDGE_BLOCKAGE)",
    )
    surge_zone_id: Optional[str] = Field(
        None,
        description="Zone ID to inject an instantaneous surge into",
    )
    surge_count: Optional[int] = Field(
        5000,
        ge=100,
        le=50000,
        description="Number of pilgrims to suddenly add during surge injection",
    )


class SimulatorStatusResponse(BaseModel):
    """Current operational state of the crowd physics simulator."""
    running: bool
    current_scenario: SimulationScenario
    tick_interval_sec: float
    total_ticks: int
    total_pilgrims_active: int
    last_tick_time: Optional[datetime] = None
    corridor_bottlenecks: List[str] = Field(default_factory=list)
