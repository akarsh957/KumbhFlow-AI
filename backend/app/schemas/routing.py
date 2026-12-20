from datetime import datetime
from typing import List, Dict, Optional, Literal, Any
from pydantic import BaseModel, Field, ConfigDict

from app.models.spatial import RiskStatus
from app.schemas.prediction import ActionCategory



class EvacuationPathDetail(BaseModel):
    """Detailed routing evaluation for an evacuation path segment."""
    path_id: str
    path_nodes: List[str] = Field(..., description="Ordered list of zone IDs from danger to safety")
    path_node_names: List[str]
    corridors_traversed: List[str]
    total_distance_meters: float
    estimated_egress_time_mins: float
    max_density_along_path: float
    safety_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Composite safety index (0=dangerous, 100=optimal free flow)",
    )
    is_emergency_corridor_used: bool


class EvacuationRoutingRequest(BaseModel):
    """Request payload to calculate optimal evacuation routes."""
    source_zone_id: str = Field(..., description="Origin zone requiring crowd evacuation")
    target_zone_id: Optional[str] = Field(
        None,
        description="Optional specific safe haven zone; if omitted, the safest buffer is chosen automatically",
    )
    evacuee_count: int = Field(2000, ge=100, description="Estimated number of pilgrims to evacuate")
    allow_emergency_corridors: bool = Field(True, description="Whether emergency-only spurs can be routed")


class EvacuationRoutingResponse(BaseModel):
    """Calculated primary and alternative evacuation paths with safety comparisons."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source_zone_id: str
    target_zone_id: str
    source_name: str
    target_name: str
    primary_evacuation_path: EvacuationPathDetail
    alternative_detour_paths: List[EvacuationPathDetail] = Field(default_factory=list)
    flow_split_recommendation: Dict[str, float] = Field(
        default_factory=dict,
        description="Recommended proportion of evacuees to direct down each path (e.g. {'path_1': 0.65, 'path_2': 0.35})",
    )


class CrowdManagementPrescription(BaseModel):
    """
    Actionable tactical order generated for field police, barricade commanders,
    and public address operators.
    """
    prescription_id: str
    target_zone_id: str
    corridor_id: Optional[str] = None
    category: ActionCategory
    priority: Literal["LOW", "MEDIUM", "HIGH", "IMMEDIATE"]
    title: str
    instruction: str
    rationale: str
    estimated_density_reduction_pct: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class PrescriptionsResponse(BaseModel):
    """Collection of active tactical intervention orders based on live telemetry."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    total_prescriptions: int
    critical_interventions: int
    choke_points_detected: List[str]
    prescriptions: List[CrowdManagementPrescription]


class RouteCalculateRequest(BaseModel):
    """Request schema for dynamic multi-mode routing calculation."""
    source_id: str = Field(..., description="Origin zone or transit hub ID (e.g. TRANSIT_PRAYAGRAJ_JN)")
    destination_id: str = Field(..., description="Target destination zone or ghat ID (e.g. GHAT_SANGAM_NOSE)")
    mode: Literal["PILGRIM", "EMERGENCY"] = Field("PILGRIM", description="Routing mode: 'PILGRIM' or 'EMERGENCY'")


class GateChecklistItem(BaseModel):
    """Sequenced physical barrier and gate control step for emergency corridors."""
    step: int
    location: str
    action: str
    priority: str
    notes: Optional[str] = None


class RouteOption(BaseModel):
    """Individual prioritized route option with distinct color styling."""
    priority_rank: int
    priority_label: str
    color: str
    ordered_nodes: List[str]
    ordered_node_names: List[str]
    total_distance_meters: float
    total_estimated_travel_time_seconds: float
    estimated_travel_time_mins: float
    max_density_encountered: float
    safety_score: float
    turn_by_turn_instructions: List[str]
    corridors_traversed: List[str]
    leaflet_polyline: List[List[float]] = Field(default_factory=list)


class RouteCalculateResponse(BaseModel):
    """Calculated dynamic route response formatted for tactical command and Leaflet.js."""
    mode: str
    source_id: str
    destination_id: str
    source_name: str
    destination_name: str
    ordered_nodes: List[str]
    ordered_node_names: List[str]
    total_distance_meters: float
    total_estimated_travel_time_seconds: float
    estimated_travel_time_mins: float
    max_density_encountered: float
    safety_score: float
    turn_by_turn_instructions: List[str]
    corridors_traversed: List[str]
    leaflet_polyline: List[List[float]] = Field(
        default_factory=list,
        description="List of [latitude, longitude] pairs for direct rendering on Leaflet maps"
    )
    alternative_routes: List[RouteOption] = Field(
        default_factory=list,
        description="All suggested routes (P1 Primary, P2 Alternate, P3 Contingency) with distinct colors"
    )
    gate_checklist: Optional[List[GateChecklistItem]] = None
    advisory: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Zone15mForecastItem(BaseModel):
    """15-minute predictive crowd density & stampede risk classification."""
    zone_id: str
    name: str
    current_density_psm: float
    predicted_density_15m_psm: float
    current_risk_status: RiskStatus
    predicted_risk_status: RiskStatus
    density_trend: Literal["RISING", "STABLE", "FALLING"]
    confidence: float
    density_momentum: float


class Zones15mForecastResponse(BaseModel):
    """System-wide 15-minute horizon predictive forecast response."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    total_zones: int
    critical_zones_count: int
    zones: List[Zone15mForecastItem]


class IncidentRecord(BaseModel):
    """Active stampede risk or density threshold breach record."""
    incident_id: str
    zone_id: str
    zone_name: str
    severity: str
    current_density: float
    predicted_density_15m: float
    trigger_time: datetime = Field(default_factory=datetime.utcnow)
    playbooks: List[str]
    status: str = "ACTIVE"


class ActiveIncidentsResponse(BaseModel):
    """Collection of currently active threshold breaches with tactical playbooks."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    active_incident_count: int
    incidents: List[IncidentRecord]

