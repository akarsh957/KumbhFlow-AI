import enum
from datetime import datetime
from typing import List, Dict, Optional, Literal, Any
from pydantic import BaseModel, Field, ConfigDict

from app.models.spatial import RiskStatus, ZoneType


class AlertSeverity(str, enum.Enum):
    """Urgency severity classification for proactive safety alerts."""
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH_RISK = "HIGH_RISK"
    CRITICAL_EVACUATION = "CRITICAL_EVACUATION"


class ActionCategory(str, enum.Enum):
    """Category of crowd control field interventions."""
    GATE_CONTROL = "GATE_CONTROL"
    CROWD_DIVERSION = "CROWD_DIVERSION"
    HOLDING_ENCLOSURE = "HOLDING_ENCLOSURE"
    PONTOON_REGULATION = "PONTOON_REGULATION"
    MEDICAL_DISPATCH = "MEDICAL_DISPATCH"
    PA_ANNOUNCEMENT = "PA_ANNOUNCEMENT"


# -----------------------------------------------------------------------------
# 1. Predictive Risk & Forecasting Schemas
# -----------------------------------------------------------------------------

class HorizonForecast(BaseModel):
    """Predicted metrics for a discrete forward lookahead window."""
    horizon_minutes: int = Field(..., description="Lookahead timeframe: 5, 15, or 30 minutes")
    predicted_headcount: int
    predicted_density_psm: float
    predicted_risk_status: RiskStatus
    stampede_probability: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Probability of dangerous crowd turbulence / stampede (0.0 to 1.0)",
    )
    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence level based on historical window stability",
    )


class ZoneRiskForecast(BaseModel):
    """Complete multi-horizon predictive profile for a specific zone."""
    model_config = ConfigDict(from_attributes=True)

    zone_id: str
    name: str
    zone_type: ZoneType
    current_density_psm: float
    current_risk_status: RiskStatus
    density_momentum_psm_per_min: float = Field(
        ...,
        description="First derivative of density over time (dρ/dt): positive means rapid accumulation",
    )
    time_to_stampede_mins: Optional[float] = Field(
        None,
        description="Minutes until critical stampede threshold (4.0 p/m^2) is breached; None if safe",
    )
    horizons: Dict[str, HorizonForecast] = Field(
        ...,
        description="Forecasts keyed by 'T+5', 'T+15', 'T+30'",
    )


class StampedeEarlyWarningAlert(BaseModel):
    """Actionable early warning alert broadcasted before physical crush occurs."""
    alert_id: str
    zone_id: str
    zone_name: str
    severity: AlertSeverity
    trigger_metric: str
    current_value: float
    threshold_value: float
    time_to_critical_mins: Optional[float]
    recommended_action_summary: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SystemPredictionSummary(BaseModel):
    """Aggregated safety forecast across the entire Kumbh Mela complex."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    overall_threat_level: RiskStatus
    zones_at_risk: List[str] = Field(default_factory=list)
    active_alerts: List[StampedeEarlyWarningAlert] = Field(default_factory=list)
    forecasts: Dict[str, ZoneRiskForecast]
