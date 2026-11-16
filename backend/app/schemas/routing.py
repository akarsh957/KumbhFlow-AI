from datetime import datetime
from typing import List, Dict, Optional, Literal, Any
from pydantic import BaseModel, Field, ConfigDict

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
