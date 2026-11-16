import pytest
from starlette.testclient import TestClient
from app.main import app
from app.services.graph_service import graph_manager
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED


@pytest.fixture(scope="module")
def client():
    """Shared FastAPI TestClient fixture."""
    graph_manager.build_graph_from_seed(KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED)
    return TestClient(app)


def test_dashboard_and_static_assets(client):
    """Verify Phase 4 Command Center HTML dashboard and static assets are served."""
    # 1. Direct /dashboard endpoint
    res_dash = client.get("/dashboard")
    assert res_dash.status_code == 200
    assert "text/html" in res_dash.headers.get("content-type", "")
    assert "KumbhFlow AI" in res_dash.text
    assert "Prayagraj" in res_dash.text
    assert "leaflet-map" in res_dash.text

    # 2. Browser request to root /
    res_root_html = client.get("/", headers={"accept": "text/html,application/xhtml+xml"})
    assert res_root_html.status_code == 200
    assert "KumbhFlow AI" in res_root_html.text

    # 3. API client request to root /
    res_root_json = client.get("/", headers={"accept": "application/json"})
    assert res_root_json.status_code == 200
    data = res_root_json.json()
    assert data["platform"] == "KumbhFlow AI v2.0"
    assert data["dashboard_url"] == "/dashboard"

    # 4. Static CSS stylesheet
    res_css = client.get("/static/css/styles.css")
    assert res_css.status_code == 200
    assert "--bg-dark" in res_css.text

    # 5. Static JS application bundle
    res_js = client.get("/static/js/app.js")
    assert res_js.status_code == 200
    assert "KumbhFlow AI" in res_js.text

    # 6. Local Leaflet assets
    res_l_js = client.get("/static/vendor/leaflet/leaflet.js")
    assert res_l_js.status_code == 200
    res_l_css = client.get("/static/vendor/leaflet/leaflet.css")
    assert res_l_css.status_code == 200

    # 7. Favicon endpoint
    res_fav = client.get("/favicon.ico")
    assert res_fav.status_code == 200


def test_spatial_geojson_endpoints_for_leaflet(client):
    """Verify Leaflet-ready GeoJSON features for zones and corridors."""
    # 1. Zones FeatureCollection
    res_zones = client.get("/api/v1/spatial/zones")
    assert res_zones.status_code == 200
    z_data = res_zones.json()
    assert z_data["type"] == "FeatureCollection"
    assert len(z_data["features"]) >= 12
    for f in z_data["features"]:
        assert f["type"] == "Feature"
        assert f["geometry"]["type"] == "Polygon"
        assert "id" in f["properties"]
        assert "name" in f["properties"]
        assert "safe_capacity" in f["properties"]
        assert len(f["properties"]["centroid"]) == 2

    # 2. Corridors FeatureCollection
    res_corr = client.get("/api/v1/spatial/corridors")
    assert res_corr.status_code == 200
    c_data = res_corr.json()
    assert c_data["type"] == "FeatureCollection"
    assert len(c_data["features"]) >= 15
    for f in c_data["features"]:
        assert f["type"] == "Feature"
        assert f["geometry"]["type"] == "LineString"
        assert "source_zone_id" in f["properties"]
        assert "target_zone_id" in f["properties"]
        assert f["properties"]["length_meters"] > 0

    # 3. Spatial Overview
    res_overview = client.get("/api/v1/spatial/overview")
    assert res_overview.status_code == 200
    overview = res_overview.json()
    assert "zones" in overview
    assert "corridors" in overview
    assert "summary" in overview
    assert overview["summary"]["total_nodes"] >= 12


def test_end_to_end_simulator_prediction_and_routing_pipeline(client):
    """
    Full end-to-end integration test of the Command Center workflow:
    1. Set Shahi Snan surge scenario.
    2. Verify live snapshot reflects state.
    3. Verify early warning alerts are generated.
    4. Compute multi-objective evacuation path.
    5. Retrieve tactical prescriptions.
    """
    # 1. Trigger Shahi Snan Surge
    res_control = client.post(
        "/api/v1/telemetry/simulator/control",
        json={"action": "set_scenario", "scenario": "SHAHI_SNAN_SURGE"},
    )
    assert res_control.status_code == 200
    assert res_control.json()["current_scenario"] == "SHAHI_SNAN_SURGE"

    # 2. Fetch live telemetry snapshot
    res_live = client.get("/api/v1/telemetry/live")
    assert res_live.status_code == 200
    live_snap = res_live.json()
    assert "zones" in live_snap
    assert len(live_snap["zones"]) >= 12

    # 3. Fetch stampede predictions & alerts
    res_forecast = client.get("/api/v1/prediction/forecast")
    assert res_forecast.status_code == 200
    forecast_data = res_forecast.json()
    assert "forecasts" in forecast_data

    res_alerts = client.get("/api/v1/prediction/alerts")
    assert res_alerts.status_code == 200
    alerts_data = res_alerts.json()
    assert isinstance(alerts_data, list)

    # 4. Dynamic Evacuation Route Solving
    res_evac = client.post(
        "/api/v1/routing/evacuate",
        json={
            "source_zone_id": "GHAT_SANGAM_NOSE",
            "target_zone_id": "HOLDING_PARADE_GROUND",
            "evacuee_count": 8000,
            "allow_emergency_corridors": True,
        },
    )
    assert res_evac.status_code == 200
    evac_data = res_evac.json()
    assert evac_data["source_zone_id"] == "GHAT_SANGAM_NOSE"
    assert evac_data["target_zone_id"] == "HOLDING_PARADE_GROUND"
    assert evac_data["primary_evacuation_path"] is not None
    assert evac_data["primary_evacuation_path"]["estimated_egress_time_mins"] > 0
    assert len(evac_data["primary_evacuation_path"]["path_nodes"]) >= 2

    # 5. Fetch Tactical Prescriptions
    res_prescriptions = client.get("/api/v1/routing/prescriptions")
    assert res_prescriptions.status_code == 200
    prescriptions = res_prescriptions.json()["prescriptions"]
    assert isinstance(prescriptions, list)
    assert len(prescriptions) >= 1
    first_p = prescriptions[0]
    assert "title" in first_p
    assert "instruction" in first_p

    # Reset simulator back to normal
    client.post(
        "/api/v1/telemetry/simulator/control",
        json={"action": "set_scenario", "scenario": "NORMAL_FLOW"},
    )
