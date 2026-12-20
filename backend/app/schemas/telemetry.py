import enum
import math
from datetime import datetime
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator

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
        and time-to-critical stampede threshold with strict finite-math guards.
        """
        safe_area = area_sq_meters if (math.isfinite(area_sq_meters) and area_sq_meters > 0.0) else 10000.0
        safe_cap = safe_capacity if safe_capacity > 0 else max(1, int(safe_area * 2.0))
        crit_cap = critical_capacity if critical_capacity > 0 else max(1, int(safe_area * 4.0))

        headcount = max(0, int(payload.headcount))
        inflow = max(0, int(payload.inflow_per_min))
        outflow = max(0, int(payload.outflow_per_min))

        raw_density = headcount / safe_area
        density = round(raw_density, 3) if math.isfinite(raw_density) else 0.0

        raw_util = (headcount / safe_cap) * 100.0
        utilization = round(raw_util, 1) if math.isfinite(raw_util) else 0.0

        net_flow = inflow - outflow
        speed_val = payload.avg_walking_speed_mps
        speed = round(max(0.0, min(3.0, speed_val)), 2) if math.isfinite(speed_val) else 0.0

        # Risk level determination
        if density >= 4.0:
            risk = RiskStatus.RED
        elif density >= 2.0:
            risk = RiskStatus.AMBER
        else:
            risk = RiskStatus.GREEN

        # Time to critical threshold (at 4.0 p/m^2)
        time_to_crit: Optional[float] = None
        if net_flow > 0:
            remaining_headroom = crit_cap - headcount
            if remaining_headroom > 0:
                ttc = remaining_headroom / net_flow
                time_to_crit = round(ttc, 1) if math.isfinite(ttc) else None
            else:
                time_to_crit = 0.0  # Already at or exceeding critical threshold

        return cls(
            zone_id=payload.zone_id,
            name=name,
            zone_type=zone_type,
            headcount=headcount,
            inflow_per_min=inflow,
            outflow_per_min=outflow,
            net_flow_rate=net_flow,
            avg_walking_speed_mps=speed,
            density_psm=density,
            capacity_utilization_pct=utilization,
            safe_capacity=safe_cap,
            critical_capacity=crit_cap,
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
    target_zone_id: Optional[str] = Field(
        None,
        description="Alias for surge_zone_id",
    )
    surge_count: Optional[int] = Field(
        5000,
        ge=100,
        le=50000,
        description="Number of pilgrims to suddenly add during surge injection",
    )
    delta_headcount: Optional[int] = Field(
        None,
        description="Alias for surge_count",
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Normalize action
            act = data.get("action")
            if isinstance(act, str):
                act_lower = act.lower()
                if act_lower in ["toggle_blockage", "blockage"]:
                    data["action"] = "set_scenario"
                    data.setdefault("scenario", SimulationScenario.PONTOON_BRIDGE_BLOCKAGE)
                else:
                    data["action"] = act_lower

            # Normalize scenario if string
            scen = data.get("scenario")
            if isinstance(scen, str):
                scen_upper = scen.upper()
                data["scenario"] = scen_upper

            # Handle aliases for zone id
            zone = data.get("surge_zone_id") or data.get("target_zone_id")
            if zone:
                data["surge_zone_id"] = zone
                data["target_zone_id"] = zone

            # Handle aliases for count
            cnt = data.get("surge_count") or data.get("delta_headcount")
            if cnt is not None:
                data["surge_count"] = cnt
                data["delta_headcount"] = cnt
        return data


class SimulatorStatusResponse(BaseModel):
    """Current operational state of the crowd physics simulator."""
    running: bool
    current_scenario: SimulationScenario
    tick_interval_sec: float
    total_ticks: int
    total_pilgrims_active: int
    last_tick_time: Optional[datetime] = None
    corridor_bottlenecks: List[str] = Field(default_factory=list)
