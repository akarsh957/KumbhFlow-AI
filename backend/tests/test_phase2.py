import asyncio
import pytest
from datetime import datetime
from fastapi.testclient import TestClient

from app.main import app
from app.models.spatial import ZoneType, RiskStatus
from app.schemas.telemetry import (
    ZoneTelemetryPayload,
    ZoneLiveState,
    SensorSourceType,
    SimulationScenario,
    SimulatorControlRequest,
)
from app.services.graph_service import graph_manager
from app.services.telemetry_service import TelemetryService
from app.services.crowd_simulator import KumbhCrowdSimulator
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED


def test_zone_live_state_calculation():
    """Verify density, capacity utilization, net flow, and risk transitions."""
    payload = ZoneTelemetryPayload(
        zone_id="GHAT_SANGAM_NOSE",
        headcount=28000,
        inflow_per_min=1200,
        outflow_per_min=800,
        avg_walking_speed_mps=0.85,
        source_sensor_type=SensorSourceType.CCTV_YOLO,
        timestamp=datetime.utcnow(),
    )

    state = ZoneLiveState.compute_from_raw(
        payload=payload,
        name="Triveni Sangam Nose",
        zone_type=ZoneType.GHAT,
        area_sq_meters=14000.0,
        safe_capacity=28000,
        critical_capacity=56000,
    )

    # 28,000 / 14,000 = 2.0 p/m^2 -> AMBER
    assert state.density_psm == 2.0
    assert state.capacity_utilization_pct == 100.0
    assert state.net_flow_rate == 400
    assert state.risk_status == RiskStatus.AMBER
    # Remaining to critical (56,000 - 28,000 = 28,000). At 400 net inflow -> 70.0 mins
    assert state.time_to_critical_mins == 70.0

    # Test RED stampede threshold transition (>= 4.0 p/m^2)
    crush_payload = ZoneTelemetryPayload(
        zone_id="GHAT_SANGAM_NOSE",
        headcount=58000,
        inflow_per_min=1500,
        outflow_per_min=200,
        avg_walking_speed_mps=0.21,
        source_sensor_type=SensorSourceType.DRONE_THERMAL,
    )
    crush_state = ZoneLiveState.compute_from_raw(
        payload=crush_payload,
        name="Triveni Sangam Nose",
        zone_type=ZoneType.GHAT,
        area_sq_meters=14000.0,
        safe_capacity=28000,
        critical_capacity=56000,
    )
    assert crush_state.density_psm >= 4.0
    assert crush_state.risk_status == RiskStatus.RED
    assert crush_state.time_to_critical_mins == 0.0


@pytest.mark.asyncio
async def test_telemetry_service_batch_ingestion():
    """Verify batch ingestion updates in-memory states and NetworkX graph weights."""
    service = TelemetryService()
    
    # Initialize basic graph nodes
    for z in KUMBH_ZONES_SEED:
        graph_manager.graph.add_node(
            z["id"],
            name=z["name"],
            safe_capacity=z["safe_capacity"],
            critical_capacity=z["critical_capacity"],
            area_sq_meters=z["area_sq_meters"],
            density_psm=0.8,
            headcount=1000,
        )

    # Ingest a surge into Kali Sadak
    payloads = [
        ZoneTelemetryPayload(
            zone_id="INT_KALI_SADAK_CHOWK",
            headcount=17000,
            inflow_per_min=1800,
            outflow_per_min=400,
            avg_walking_speed_mps=0.25,
            source_sensor_type=SensorSourceType.SIMULATOR,
        )
    ]

    states = await service.ingest_batch(payloads)
    assert len(states) == 1
    assert states[0].zone_id == "INT_KALI_SADAK_CHOWK"
    assert states[0].risk_status == RiskStatus.RED  # 17000 / 4200 = 4.04 p/m^2

    # Verify sliding-window history is populated
    history = await service.get_zone_history("INT_KALI_SADAK_CHOWK")
    assert len(history) >= 1
    assert history[0]["headcount"] == 17000

    # Verify NetworkX node was synchronized
    assert graph_manager.graph.nodes["INT_KALI_SADAK_CHOWK"]["headcount"] == 17000


def test_crowd_simulator_physics_and_scenarios():
    """Test Weidmann walking speed decay, scenario switching, and surge injection."""
    sim = KumbhCrowdSimulator(tick_interval_sec=3.0)

    # 1. Test Greenshields/Weidmann walking speed decay
    speed_free_flow = sim._calculate_walking_speed(density=0.5)
    speed_dense = sim._calculate_walking_speed(density=2.0)
    speed_crush = sim._calculate_walking_speed(density=4.5)
    assert speed_free_flow > 1.0
    assert speed_dense < speed_free_flow
    assert speed_crush <= 0.25

    # 2. Test Step Execution
    payloads = sim.step()
    assert len(payloads) == len(KUMBH_ZONES_SEED)
    assert sim.total_ticks == 1

    # 3. Test Surge Injection
    initial_count = sim.headcounts["GHAT_SANGAM_NOSE"]
    sim.inject_surge("GHAT_SANGAM_NOSE", 5000)
    assert sim.headcounts["GHAT_SANGAM_NOSE"] == initial_count + 5000

    # 4. Test Scenario Switching (Pontoon Blockage)
    sim.set_scenario(SimulationScenario.PONTOON_BRIDGE_BLOCKAGE)
    assert sim.scenario == SimulationScenario.PONTOON_BRIDGE_BLOCKAGE
    assert "CORR_SANGAM_TO_PONTOON_2" in sim.blocked_corridors
    assert sim.blocked_corridors["CORR_SANGAM_TO_PONTOON_2"] == 0.10


def test_fastapi_telemetry_endpoints():
    """Verify REST endpoints for live state, batch ingest, and simulator controls."""
    with TestClient(app) as client:
        # GET /api/v1/telemetry/live
        res_live = client.get("/api/v1/telemetry/live")
        assert res_live.status_code == 200
        data_live = res_live.json()
        assert "zones" in data_live
        assert "active_scenario" in data_live

        # GET /api/v1/telemetry/simulator/status
        res_status = client.get("/api/v1/telemetry/simulator/status")
        assert res_status.status_code == 200
        assert "running" in res_status.json()

        # POST /api/v1/telemetry/simulator/control (set scenario to SHAHI_SNAN_SURGE)
        res_ctrl = client.post(
            "/api/v1/telemetry/simulator/control",
            json={
                "action": "set_scenario",
                "scenario": "SHAHI_SNAN_SURGE",
            },
        )
        assert res_ctrl.status_code == 200
        assert res_ctrl.json()["current_scenario"] == "SHAHI_SNAN_SURGE"

        # POST /api/v1/telemetry/simulator/control (inject surge)
        res_surge = client.post(
            "/api/v1/telemetry/simulator/control",
            json={
                "action": "inject_surge",
                "surge_zone_id": "GHAT_SANGAM_NOSE",
                "surge_count": 5000,
            },
        )
        assert res_surge.status_code == 200
