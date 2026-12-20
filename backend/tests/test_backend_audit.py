import math
from datetime import datetime, timezone
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.models.spatial import ZoneType, RiskStatus
from app.schemas.telemetry import (
    ZoneTelemetryPayload,
    ZoneLiveState,
    SimulationScenario,
)
from app.services.crowd_simulator import crowd_simulator
from app.services.graph_service import graph_manager
from app.services.ml_forecaster import ml_forecaster
from app.services.telemetry_service import telemetry_service


def test_finite_math_invariants_zero_area_and_capacity():
    """Verify ZeroDivisionError and NaN/Inf are impossible in ZoneLiveState."""
    payload = ZoneTelemetryPayload(
        zone_id="TEST_ZERO",
        headcount=0,
        inflow_per_min=100,
        outflow_per_min=50,
        avg_walking_speed_mps=0.0,
        timestamp=datetime.now(timezone.utc),
    )
    state = ZoneLiveState.compute_from_raw(
        payload=payload,
        name="Zero Area Sector",
        zone_type=ZoneType.HOLDING_AREA,
        area_sq_meters=0.0,
        safe_capacity=0,
        critical_capacity=0,
    )
    assert math.isfinite(state.density_psm)
    assert math.isfinite(state.capacity_utilization_pct)
    assert math.isfinite(state.avg_walking_speed_mps)
    assert state.density_psm == 0.0
    assert state.risk_status == RiskStatus.GREEN
    assert state.safe_capacity > 0
    assert state.critical_capacity > 0


def test_ml_forecaster_cold_start_and_capped_history():
    """Ensure ML forecaster handles empty, 1-tick, and 30-tick histories cleanly."""
    payload = ZoneTelemetryPayload(
        zone_id="GHAT_SANGAM_NOSE",
        headcount=18000,
        inflow_per_min=900,
        outflow_per_min=700,
        avg_walking_speed_mps=0.8,
        timestamp=datetime.now(timezone.utc),
    )
    state = ZoneLiveState.compute_from_raw(
        payload=payload,
        name="Sangam Nose",
        zone_type=ZoneType.GHAT,
        area_sq_meters=14000.0,
        safe_capacity=28000,
        critical_capacity=56000,
    )

    for hist in (
        [],
        [{"density_psm": 1.2}],
        [{"density_psm": 1.1 + i * 0.01} for i in range(30)],
    ):
        feats = ml_forecaster.extract_features("GHAT_SANGAM_NOSE", state, hist)
        assert np.all(np.isfinite(feats))
        pred = ml_forecaster.predict_zone_15m("GHAT_SANGAM_NOSE", state, hist)
        assert math.isfinite(pred.predicted_density_15m_psm)
        assert pred.predicted_risk_status in (RiskStatus.GREEN, RiskStatus.AMBER, RiskStatus.RED)


def test_health_simulator_scenarios_blockage_restoration_and_routing():
    """End-to-end audit test across health, scenarios, blockage restoration, live, predict, and routing."""
    with TestClient(app) as client:
        # 1. GET /api/v1/health
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        h_json = h.json()
        assert "database" in h_json
        assert "redis" in h_json
        assert "simulator" in h_json
        assert h_json["spatial_graph"]["status"] == "ready"

        # 2. Cycle all 4 scenarios
        for scen in (
            "NORMAL_FLOW",
            "SHAHI_SNAN_SURGE",
            "PONTOON_BRIDGE_BLOCKAGE",
            "EMERGENCY_EVACUATION",
        ):
            r = client.post(
                "/api/v1/simulator/control",
                json={"action": "set_scenario", "scenario": scen},
            )
            assert r.status_code == 200
            assert r.json()["current_scenario"] == scen

            if scen == "PONTOON_BRIDGE_BLOCKAGE":
                live_blk = client.get("/api/v1/telemetry/live").json()
                assert any(c["is_blocked"] for c in live_blk["corridors"])

                # Both PILGRIM and EMERGENCY routing must succeed under blockage
                rp = client.post(
                    "/api/v1/route/calculate",
                    json={
                        "source_id": "TRANSIT_PRAYAGRAJ_JN",
                        "destination_id": "GHAT_SANGAM_NOSE",
                        "mode": "PILGRIM",
                    },
                )
                assert rp.status_code == 200
                assert len(rp.json()["ordered_nodes"]) >= 2

                re = client.post(
                    "/api/v1/route/calculate",
                    json={
                        "source_id": "CAMP_SECTOR_4_MEDICAL",
                        "destination_id": "GHAT_SANGAM_NOSE",
                        "mode": "EMERGENCY",
                    },
                )
                assert re.status_code == 200
                assert re.json()["gate_checklist"] is not None

        # 3. +5k Surge injection
        surge = client.post(
            "/api/v1/simulator/control",
            json={"action": "INJECT_SURGE", "target_zone_id": "GHAT_SANGAM_NOSE", "delta_headcount": 5000},
        )
        assert surge.status_code == 200

        # 4. Reset restores NORMAL_FLOW and clears all corridor blockages
        rst = client.post("/api/v1/simulator/control", json={"action": "reset"})
        assert rst.status_code == 200
        assert rst.json()["current_scenario"] == "NORMAL_FLOW"
        assert rst.json()["corridor_bottlenecks"] == []

        live_rst = client.get("/api/v1/telemetry/live").json()
        assert not any(c["is_blocked"] for c in live_rst["corridors"])
        for z in live_rst["zones"].values():
            assert z["risk_status"] in ("GREEN", "AMBER", "RED")
            assert math.isfinite(z["density_psm"])

        # 5. Forecast endpoint remains healthy after scenario churn
        pred = client.get("/api/v1/predict/zones")
        assert pred.status_code == 200
        assert pred.json()["total_zones"] == 12
