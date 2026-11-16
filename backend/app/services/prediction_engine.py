import logging
import math
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

from app.models.spatial import RiskStatus, ZoneType
from app.schemas.telemetry import ZoneLiveState
from app.schemas.prediction import (
    HorizonForecast,
    ZoneRiskForecast,
    StampedeEarlyWarningAlert,
    SystemPredictionSummary,
    AlertSeverity,
)
from app.services.telemetry_service import telemetry_service
from app.seed.seed_data import KUMBH_ZONES_SEED

logger = logging.getLogger("kumbhflow.prediction")


class StampedePredictionEngine:
    """
    Predictive crowd surge forecasting & stampede early-warning engine.
    Uses time-series density momentum, Greenshields velocity decay, and
    logistic turbulence probability models to predict crowd crushes
    5 to 30 minutes before they physically materialize.
    """

    def __init__(self) -> None:
        self.alert_history: List[StampedeEarlyWarningAlert] = []

    def calculate_stampede_probability(
        self,
        density: float,
        momentum: float,
        walking_speed: float,
    ) -> float:
        """
        Computes calibrated stampede probability P(stampede) in [0.0, 1.0] using
        crowd turbulence logit scoring:
          z = 1.8*(density - 2.8) + 4.5*momentum + 2.5*(1.1 - walking_speed)
        """
        z = (
            1.85 * (density - 2.8)
            + 4.20 * momentum
            + 2.60 * (1.15 - max(0.15, walking_speed))
        )
        # Clamped sigmoid
        z_clamped = max(-15.0, min(15.0, z))
        prob = 1.0 / (1.0 + math.exp(-z_clamped))
        return round(prob, 3)

    def forecast_zone(
        self,
        state: ZoneLiveState,
        history: List[Dict[str, Any]],
    ) -> ZoneRiskForecast:
        """
        Projects crowd density and stampede probability for T+5, T+15, and T+30 minutes.
        """
        # 1. Compute density momentum (dρ/dt in persons/m^2 per minute)
        area = state.safe_capacity / 2.0  # safe_capacity = area * 2.0
        net_flow = state.inflow_per_min - state.outflow_per_min
        
        # Estimate theoretical rate of density change
        rate_from_flow = net_flow / max(100.0, area)

        # Incorporate historical slope if available
        if len(history) >= 2:
            try:
                hist_d1 = history[0].get("density_psm", state.density_psm)
                hist_d2 = history[-1].get("density_psm", state.density_psm)
                dt_mins = max(0.1, (len(history) * 3.0) / 60.0)
                observed_slope = (hist_d1 - hist_d2) / dt_mins
                # Weighted blend between instantaneous flow rate and observed slope
                momentum = 0.6 * rate_from_flow + 0.4 * observed_slope
            except Exception:
                momentum = rate_from_flow
        else:
            momentum = rate_from_flow

        momentum = round(momentum, 3)

        # 2. Time to critical stampede threshold (4.0 p/m^2)
        time_to_stampede = None
        if state.density_psm >= 4.0:
            time_to_stampede = 0.0
        elif momentum > 0.005:
            density_headroom = 4.0 - state.density_psm
            time_to_stampede = round(density_headroom / momentum, 1)

        # 3. Compute Multi-Horizon Forecasts (T+5, T+15, T+30)
        horizons: Dict[str, HorizonForecast] = {}
        for h_mins in [5, 15, 30]:
            # Apply physical saturation damping: crowd ingress naturally chokes as space vanishes
            saturation_factor = max(0.2, 1.0 - (state.density_psm / 5.5))
            projected_density = max(
                0.2,
                state.density_psm + (momentum * h_mins * saturation_factor),
            )
            projected_density = round(projected_density, 2)
            projected_headcount = int(projected_density * area)

            # Determine risk tier
            if projected_density >= 4.0:
                p_risk = RiskStatus.RED
            elif projected_density >= 2.0:
                p_risk = RiskStatus.AMBER
            else:
                p_risk = RiskStatus.GREEN

            # Projected walking velocity (Weidmann)
            proj_speed = max(0.18, 1.35 * math.exp(-0.45 * projected_density))

            prob = self.calculate_stampede_probability(
                density=projected_density,
                momentum=momentum,
                walking_speed=proj_speed,
            )

            # Confidence decays with larger forward lookahead
            confidence = max(0.60, round(0.96 - (h_mins * 0.01), 2))

            horizons[f"T+{h_mins}"] = HorizonForecast(
                horizon_minutes=h_mins,
                predicted_headcount=projected_headcount,
                predicted_density_psm=projected_density,
                predicted_risk_status=p_risk,
                stampede_probability=prob,
                confidence_score=confidence,
            )

        return ZoneRiskForecast(
            zone_id=state.zone_id,
            name=state.name,
            zone_type=state.zone_type,
            current_density_psm=state.density_psm,
            current_risk_status=state.risk_status,
            density_momentum_psm_per_min=momentum,
            time_to_stampede_mins=time_to_stampede,
            horizons=horizons,
        )

    def generate_alerts(
        self,
        forecasts: Dict[str, ZoneRiskForecast],
    ) -> List[StampedeEarlyWarningAlert]:
        """
        Evaluates active thresholds across all zones and generates actionable alerts.
        """
        alerts: List[StampedeEarlyWarningAlert] = []

        for zid, forecast in forecasts.items():
            curr_d = forecast.current_density_psm
            t15 = forecast.horizons.get("T+15")
            prob_t15 = t15.stampede_probability if t15 else 0.0

            # 1. Critical Stampede Threshold (RED / >=4.0 p/m^2)
            if curr_d >= 4.0:
                alerts.append(
                    StampedeEarlyWarningAlert(
                        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        zone_id=zid,
                        zone_name=forecast.name,
                        severity=AlertSeverity.CRITICAL_EVACUATION,
                        trigger_metric="Current Crowd Density",
                        current_value=curr_d,
                        threshold_value=4.0,
                        time_to_critical_mins=0.0,
                        recommended_action_summary=(
                            f"IMMEDIATE EVACUATION: Critical crush density {curr_d} p/m2 at {forecast.name}. "
                            "Halt all incoming corridors and activate emergency evacuation spurs."
                        ),
                    )
                )

            # 2. Predictive Surge Warning (Projected to hit critical within 15 mins)
            elif (t15 and t15.predicted_density_psm >= 3.8) or prob_t15 >= 0.70:
                alerts.append(
                    StampedeEarlyWarningAlert(
                        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        zone_id=zid,
                        zone_name=forecast.name,
                        severity=AlertSeverity.HIGH_RISK,
                        trigger_metric="T+15 Forecasted Surge",
                        current_value=t15.predicted_density_psm,
                        threshold_value=3.8,
                        time_to_critical_mins=forecast.time_to_stampede_mins,
                        recommended_action_summary=(
                            f"PROACTIVE DIVERSION: {forecast.name} projected to breach stampede threshold in "
                            f"{forecast.time_to_stampede_mins or 15} mins (P={int(prob_t15*100)}%). "
                            "Divert 50% inflow to holding enclosures immediately."
                        ),
                    )
                )

            # 3. High Density Warning (AMBER / >=2.5 p/m^2 with positive momentum)
            elif curr_d >= 2.5 and forecast.density_momentum_psm_per_min > 0.05:
                alerts.append(
                    StampedeEarlyWarningAlert(
                        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        zone_id=zid,
                        zone_name=forecast.name,
                        severity=AlertSeverity.WARNING,
                        trigger_metric="Accelerating Inflow Momentum",
                        current_value=curr_d,
                        threshold_value=2.5,
                        time_to_critical_mins=forecast.time_to_stampede_mins,
                        recommended_action_summary=(
                            f"REGULATION REQUIRED: Rapid density accumulation ({forecast.density_momentum_psm_per_min:+.2f} p/m2/min) "
                            f"at {forecast.name}. Regulate upstream feeder gates."
                        ),
                    )
                )

        self.alert_history = alerts
        return alerts

    async def get_system_predictions(self) -> SystemPredictionSummary:
        """
        Consolidates live telemetry and computes forecasts across all 12 zones.
        """
        live_states = await telemetry_service.get_live_states()
        forecasts: Dict[str, ZoneRiskForecast] = {}
        zones_at_risk: List[str] = []

        overall_threat = RiskStatus.GREEN

        for zid, state in live_states.items():
            history = await telemetry_service.get_zone_history(zid)
            forecast = self.forecast_zone(state, history)
            forecasts[zid] = forecast

            if forecast.current_risk_status == RiskStatus.RED:
                overall_threat = RiskStatus.RED
                zones_at_risk.append(zid)
            elif (
                forecast.current_risk_status == RiskStatus.AMBER
                or forecast.horizons["T+15"].predicted_risk_status == RiskStatus.RED
            ):
                if overall_threat != RiskStatus.RED:
                    overall_threat = RiskStatus.AMBER
                zones_at_risk.append(zid)

        alerts = self.generate_alerts(forecasts)

        return SystemPredictionSummary(
            timestamp=datetime.utcnow(),
            overall_threat_level=overall_threat,
            zones_at_risk=zones_at_risk,
            active_alerts=alerts,
            forecasts=forecasts,
        )


# Global singleton instance
prediction_engine = StampedePredictionEngine()
