import pytest
import math
from datetime import datetime
from starlette.testclient import TestClient


from app.main import app
from app.models.spatial import RiskStatus, ZoneType
from app.schemas.prediction import (
    AlertSeverity,
    ActionCategory,
    ZoneRiskForecast,
    SystemPredictionSummary,
)
from app.schemas.telemetry import ZoneLiveState
from app.services.prediction_engine import (
    StampedePredictionEngine,
    prediction_engine,
)
from app.services.routing_engine import (
    DynamicRoutingEngine,
    routing_engine,
)
from app.services.telemetry_service import telemetry_service
from app.services.graph_service import graph_manager
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED


def setup_module(module):
    """Ensure in-memory graph is initialized for routing tests."""
    graph_manager.build_graph_from_seed(KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED)


def test_stampede_probability_calculation():
    """Verify calibrated logit turbulence curve for stampede probabilities."""
    engine = StampedePredictionEngine()

    # 1. Calm, sparse conditions (density=0.5, zero momentum, free speed=1.1)
    p_calm = engine.calculate_stampede_probability(density=0.5, momentum=0.0, walking_speed=1.1)
    assert 0.0 <= p_calm < 0.05

    # 2. Moderate density (density=2.0, walking_speed=0.6)
    p_moderate = engine.calculate_stampede_probability(density=2.0, momentum=0.02, walking_speed=0.6)
    assert p_calm < p_moderate <= 0.60

    # 3. Severe surge / crush threshold (density=4.2, momentum=0.15, walking_speed=0.2)
    p_critical = engine.calculate_stampede_probability(density=4.2, momentum=0.15, walking_speed=0.2)
    assert p_critical >= 0.85


def test_zone_forecast_multi_horizons_and_momentum():
    """Test T+5, T+15, T+30 projection and time-to-stampede calculation."""
    engine = StampedePredictionEngine()

    sample_state = ZoneLiveState(
        zone_id="GHAT_SANGAM_NOSE",
        name="Sangam Nose Ghat",
        zone_type=ZoneType.GHAT,
        headcount=45000,
        safe_capacity=30000,
        critical_capacity=60000,
        density_psm=3.0,
        capacity_utilization_pct=150.0,
        risk_status=RiskStatus.AMBER,
        inflow_per_min=1200,
        outflow_per_min=800,
        net_flow_rate=400,
        avg_walking_speed_mps=0.35,
        last_updated=datetime.utcnow(),
    )

    history = [
        {"density_psm": 3.0, "headcount": 45000},
        {"density_psm": 2.8, "headcount": 42000},
        {"density_psm": 2.6, "headcount": 39000},
    ]

    forecast = engine.forecast_zone(sample_state, history)

    assert forecast.zone_id == "GHAT_SANGAM_NOSE"
    assert forecast.current_density_psm == 3.0
    assert forecast.current_risk_status == RiskStatus.AMBER
    assert forecast.density_momentum_psm_per_min > 0.0
    assert forecast.time_to_stampede_mins is not None
    assert forecast.time_to_stampede_mins > 0

    # Multi-horizon checks
    assert "T+5" in forecast.horizons
    assert "T+15" in forecast.horizons
    assert "T+30" in forecast.horizons

    t5 = forecast.horizons["T+5"]
    t15 = forecast.horizons["T+15"]
    assert t5.predicted_density_psm <= t15.predicted_density_psm
    assert t5.confidence_score > t15.confidence_score


def test_prediction_alert_generation():
    """Test triggering of CRITICAL_EVACUATION, HIGH_RISK, and WARNING alerts."""
    engine = StampedePredictionEngine()

    sample_critical = ZoneLiveState(
        zone_id="GHAT_SANGAM_NOSE",
        name="Sangam Nose Ghat",
        zone_type=ZoneType.GHAT,
        headcount=65000,
        safe_capacity=30000,
        critical_capacity=60000,
        density_psm=4.33,
        capacity_utilization_pct=216.7,
        risk_status=RiskStatus.RED,
        inflow_per_min=2000,
        outflow_per_min=500,
        net_flow_rate=1500,
        avg_walking_speed_mps=0.18,
        last_updated=datetime.utcnow(),
    )
    fc_critical = engine.forecast_zone(sample_critical, [])

    alerts = engine.generate_alerts({"GHAT_SANGAM_NOSE": fc_critical})
    assert len(alerts) >= 1
    crit_alert = alerts[0]
    assert crit_alert.severity == AlertSeverity.CRITICAL_EVACUATION
    assert crit_alert.zone_id == "GHAT_SANGAM_NOSE"
    assert crit_alert.threshold_value == 4.0


def test_dynamic_evacuation_routing():
    """Test primary route calculation, alternative detours, and flow split."""
    engine = DynamicRoutingEngine()

    source = "GHAT_SANGAM_NOSE"
    target = "HOLDING_PARADE_GROUND"

    response = engine.find_evacuation_routes(
        source_zone_id=source,
        target_zone_id=target,
        evacuee_count=5000,
        allow_emergency_corridors=True,
    )

    assert response.source_zone_id == source
    assert response.target_zone_id == target
    assert len(response.primary_evacuation_path.path_nodes) >= 2
    assert response.primary_evacuation_path.path_nodes[0] == source
    assert response.primary_evacuation_path.path_nodes[-1] == target
    assert response.primary_evacuation_path.total_distance_meters > 0
    assert response.primary_evacuation_path.safety_score >= 0.0

    # Flow split sum must equal 1.0 (or 100%)
    total_split = sum(response.flow_split_recommendation.values())
    assert 0.98 <= total_split <= 1.02


def test_tactical_crowd_prescriptions():
    """Test rule-based tactical prescriptions generation across sectors."""
    engine = DynamicRoutingEngine()

    # Pre-populate state in telemetry service
    telemetry_service._memory_zone_states["GHAT_SANGAM_NOSE"] = ZoneLiveState(
        zone_id="GHAT_SANGAM_NOSE",
        name="Sangam Nose Ghat",
        zone_type=ZoneType.GHAT,
        headcount=42000,
        safe_capacity=30000,
        critical_capacity=60000,
        density_psm=2.8,
        capacity_utilization_pct=140.0,
        risk_status=RiskStatus.AMBER,
        inflow_per_min=1500,
        outflow_per_min=1000,
        net_flow_rate=500,
        avg_walking_speed_mps=0.45,
        last_updated=datetime.utcnow(),
    )

    import asyncio
    prescriptions_resp = asyncio.run(engine.generate_prescriptions())

    assert prescriptions_resp.total_prescriptions >= 1
    assert any(p.target_zone_id in ["GHAT_SANGAM_NOSE", "INT_TRIVENI_MARG_CROSS"] for p in prescriptions_resp.prescriptions)


def test_fastapi_prediction_and_routing_endpoints():
    """Verify REST endpoints for /prediction/forecast, /prediction/alerts, /routing/evacuate, and /routing/prescriptions."""
    with TestClient(app) as client:
        # 1. GET /api/v1/prediction/forecast
        res_fc = client.get("/api/v1/prediction/forecast")
        assert res_fc.status_code == 200
        data_fc = res_fc.json()
        assert "overall_threat_level" in data_fc
        assert "forecasts" in data_fc
        assert len(data_fc["forecasts"]) > 0

        # 2. GET /api/v1/prediction/forecast/{zone_id}
        res_z = client.get("/api/v1/prediction/forecast/GHAT_SANGAM_NOSE")
        assert res_z.status_code == 200
        data_z = res_z.json()
        assert data_z["zone_id"] == "GHAT_SANGAM_NOSE"
        assert "T+15" in data_z["horizons"]

        # 3. GET /api/v1/prediction/forecast/INVALID_ID -> 404
        res_inv = client.get("/api/v1/prediction/forecast/NON_EXISTENT_ZONE")
        assert res_inv.status_code == 404

        # 4. GET /api/v1/prediction/alerts
        res_alerts = client.get("/api/v1/prediction/alerts")
        assert res_alerts.status_code == 200
        assert isinstance(res_alerts.json(), list)

        # 5. POST /api/v1/routing/evacuate
        res_evac_post = client.post(
            "/api/v1/routing/evacuate",
            json={
                "source_zone_id": "GHAT_SANGAM_NOSE",
                "target_zone_id": "HOLDING_PARADE_GROUND",
                "evacuee_count": 3000,
                "allow_emergency_corridors": True,
            },
        )
        assert res_evac_post.status_code == 200
        evac_data = res_evac_post.json()
        assert evac_data["source_zone_id"] == "GHAT_SANGAM_NOSE"
        assert "primary_evacuation_path" in evac_data
        assert "flow_split_recommendation" in evac_data

        # 6. GET /api/v1/routing/evacuate
        res_evac_get = client.get(
            "/api/v1/routing/evacuate?source_zone_id=GHAT_SANGAM_NOSE&target_zone_id=HOLDING_PARADE_GROUND"
        )
        assert res_evac_get.status_code == 200
        assert res_evac_get.json()["target_zone_id"] == "HOLDING_PARADE_GROUND"

        # 7. GET /api/v1/routing/prescriptions
        res_rx = client.get("/api/v1/routing/prescriptions")
        assert res_rx.status_code == 200
        rx_data = res_rx.json()
        assert "prescriptions" in rx_data
        assert "critical_interventions" in rx_data


def test_kumbh_crowd_forecaster_features_and_prediction():
    """Verify KumbhCrowdForecaster feature extraction, 15m regression prediction, and watchdog."""
    from app.services.ml_forecaster import KumbhCrowdForecaster

    forecaster = KumbhCrowdForecaster()
    assert forecaster.is_trained is True
    assert forecaster.model is not None

    sample_state = ZoneLiveState(
        zone_id="INT_KALI_SADAK_CHOWK",
        name="Kali Sadak Funnel Choke-Point Intersection",
        zone_type=ZoneType.INTERSECTION,
        headcount=12000,
        safe_capacity=8400,
        critical_capacity=16800,
        density_psm=2.85,
        capacity_utilization_pct=142.8,
        risk_status=RiskStatus.AMBER,
        inflow_per_min=1100,
        outflow_per_min=700,
        net_flow_rate=400,
        avg_walking_speed_mps=0.45,
        last_updated=datetime.utcnow(),
    )

    history = [
        {"density_psm": 2.85, "inflow_rate": 1100, "outflow_rate": 700},
        {"density_psm": 2.60, "inflow_rate": 1050, "outflow_rate": 720},
        {"density_psm": 2.30, "inflow_rate": 1000, "outflow_rate": 750},
    ]

    # 1. Feature extraction verification
    feats = forecaster.extract_features(
        zone_id="INT_KALI_SADAK_CHOWK",
        live_state=sample_state,
        history=history,
        shahi_snan_multiplier=1.8,
    )
    assert len(feats) == 14
    assert pytest.approx(float(feats[0]), 0.01) == 2.85  # current_density
    assert pytest.approx(float(feats[1]), 0.01) == 2.85  # lag 1
    assert pytest.approx(float(feats[2]), 0.01) == 2.60  # lag 2
    assert pytest.approx(float(feats[3]), 0.01) == 2.30  # lag 3
    assert pytest.approx(float(feats[12]), 0.01) == 1.8  # shahi_snan_multiplier


    # 2. 15-minute prediction
    item = forecaster.predict_zone_15m(
        zone_id="INT_KALI_SADAK_CHOWK",
        live_state=sample_state,
        history=history,
        shahi_snan_multiplier=1.8,
    )
    assert item.zone_id == "INT_KALI_SADAK_CHOWK"
    assert item.current_density_psm == 2.85
    assert item.predicted_density_15m_psm > item.current_density_psm
    assert item.predicted_risk_status in [RiskStatus.AMBER, RiskStatus.RED]
    assert item.density_trend in ["RISING", "STABLE"]
    assert 0.0 <= item.confidence <= 1.0


@pytest.mark.asyncio
async def test_kumbh_crowd_forecaster_threshold_watchdog():
    """Verify watchdog triggers automated CRITICAL_WARNING and playbooks at density >= 4.0."""
    from app.services.ml_forecaster import KumbhCrowdForecaster
    from app.schemas.routing import Zone15mForecastItem

    forecaster = KumbhCrowdForecaster()

    critical_item = Zone15mForecastItem(
        zone_id="GHAT_SANGAM_NOSE",
        name="Triveni Sangam Nose",
        current_density_psm=4.2,
        predicted_density_15m_psm=4.8,
        current_risk_status=RiskStatus.RED,
        predicted_risk_status=RiskStatus.RED,
        density_trend="RISING",
        confidence=0.95,
        density_momentum=0.08,
    )

    incidents = await forecaster.evaluate_watchdog([critical_item])
    assert len(incidents) == 1
    inc = incidents[0]
    assert inc.zone_id == "GHAT_SANGAM_NOSE"
    assert inc.severity == "CRITICAL_WARNING"
    assert len(inc.playbooks) >= 3
    assert any("GATE_RESTRICTION" in p for p in inc.playbooks)

    # Check active incidents registry
    active_resp = forecaster.get_active_incidents()
    assert active_resp.active_incident_count >= 1
    assert any(i.zone_id == "GHAT_SANGAM_NOSE" for i in active_resp.incidents)


def test_kumbh_router_dynamic_weights_and_hard_locks():
    """Verify dynamic congestion penalty exponent and hard-lock barriers."""
    from app.services.router import KumbhRouter

    router = KumbhRouter()
    edge_dummy = {"length_meters": 1000.0, "is_emergency_corridor": False}

    # Under low density (1.0 p/m^2), weight is close to base travel time (800 seconds)
    graph_manager.graph.nodes["INT_KALI_SADAK_CHOWK"]["density_psm"] = 1.0
    w_calm = router.compute_dynamic_weight("HOLDING_PARADE_GROUND", "INT_KALI_SADAK_CHOWK", edge_dummy, mode="PILGRIM")
    assert 800.0 <= w_calm < 900.0

    # Under near-critical density (3.5 p/m^2), penalty increases substantially
    graph_manager.graph.nodes["INT_KALI_SADAK_CHOWK"]["density_psm"] = 3.5
    w_congested = router.compute_dynamic_weight("HOLDING_PARADE_GROUND", "INT_KALI_SADAK_CHOWK", edge_dummy, mode="PILGRIM")
    assert w_congested > w_calm * 2.0

    # Under critical stampede density (4.2 p/m^2), hard-lock sets weight to infinity for pilgrims
    graph_manager.graph.nodes["INT_KALI_SADAK_CHOWK"]["density_psm"] = 4.2
    w_locked = router.compute_dynamic_weight("HOLDING_PARADE_GROUND", "INT_KALI_SADAK_CHOWK", edge_dummy, mode="PILGRIM")
    assert w_locked == float("inf")

    # In EMERGENCY mode, hard-lock is bypassed for priority clearance
    w_emerg = router.compute_dynamic_weight("HOLDING_PARADE_GROUND", "INT_KALI_SADAK_CHOWK", edge_dummy, mode="EMERGENCY")
    assert math.isfinite(w_emerg)

    # Reset density
    graph_manager.graph.nodes["INT_KALI_SADAK_CHOWK"]["density_psm"] = 0.85


def test_kumbh_router_pilgrim_and_emergency_routes():
    """Verify calculation of pilgrim routes and emergency corridors with gate checklist."""
    from app.services.router import KumbhRouter

    router = KumbhRouter()

    # 1. Pilgrim Route from Prayagraj Junction to Sangam Nose
    p_route = router.get_pilgrim_route("TRANSIT_PRAYAGRAJ_JN", "GHAT_SANGAM_NOSE")
    assert p_route.mode == "PILGRIM"
    assert p_route.ordered_nodes[0] == "TRANSIT_PRAYAGRAJ_JN"
    assert p_route.ordered_nodes[-1] == "GHAT_SANGAM_NOSE"
    assert p_route.total_distance_meters > 0.0
    assert p_route.total_estimated_travel_time_seconds > 0.0
    assert len(p_route.leaflet_polyline) > 0
    assert len(p_route.turn_by_turn_instructions) > 0

    # 2. Emergency Route from Hospital to Sangam Nose with Gate-Opening Checklist
    e_route = router.get_emergency_corridor("GHAT_SANGAM_NOSE")
    assert e_route.mode == "EMERGENCY"
    assert e_route.destination_id == "GHAT_SANGAM_NOSE"
    assert e_route.gate_checklist is not None
    assert len(e_route.gate_checklist) >= 3
    assert e_route.gate_checklist[0].action == "OPEN_BARRIER_IMMEDIATE"


def test_new_phase3_api_endpoints():
    """Verify REST endpoints for /predict/zones, /route/calculate, and /incidents/active."""
    with TestClient(app) as client:
        # 1. GET /api/v1/predict/zones
        res_pred = client.get("/api/v1/predict/zones")
        assert res_pred.status_code == 200
        data_pred = res_pred.json()
        assert "total_zones" in data_pred
        assert "zones" in data_pred
        assert len(data_pred["zones"]) == 12

        # 2. POST /api/v1/route/calculate (PILGRIM mode)
        res_route = client.post(
            "/api/v1/route/calculate",
            json={
                "source_id": "TRANSIT_PRAYAGRAJ_JN",
                "destination_id": "GHAT_SANGAM_NOSE",
                "mode": "PILGRIM",
            },
        )
        assert res_route.status_code == 200
        data_route = res_route.json()
        assert data_route["mode"] == "PILGRIM"
        assert data_route["source_id"] == "TRANSIT_PRAYAGRAJ_JN"
        assert "ordered_nodes" in data_route
        assert "leaflet_polyline" in data_route
        assert "total_distance_meters" in data_route

        # 3. POST /api/v1/route/calculate (EMERGENCY mode)
        res_emerg = client.post(
            "/api/v1/route/calculate",
            json={
                "source_id": "MED_CENTRAL_HOSPITAL",
                "destination_id": "GHAT_SANGAM_NOSE",
                "mode": "EMERGENCY",
            },
        )
        assert res_emerg.status_code == 200
        data_emerg = res_emerg.json()
        assert data_emerg["mode"] == "EMERGENCY"
        assert data_emerg["gate_checklist"] is not None

        # 4. GET /api/v1/incidents/active
        res_inc = client.get("/api/v1/incidents/active")
        assert res_inc.status_code == 200
        data_inc = res_inc.json()
        assert "active_incident_count" in data_inc
        assert "incidents" in data_inc

