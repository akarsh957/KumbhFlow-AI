import asyncio
import os
import pytest
from app.core.config import Settings
from app.models.spatial import Zone, Corridor, ZoneType, RiskStatus
from app.schemas.spatial import (
    zone_orm_to_geojson,
    corridor_orm_to_geojson,
    ZoneFeatureCollection,
    CorridorFeatureCollection,
)
from app.services.graph_service import KumbhGraphService
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED
from geoalchemy2.elements import WKTElement


def test_settings_url_normalization():
    """Verify Neon/Supabase standard postgres:// URLs are converted to postgresql+asyncpg://"""
    s = Settings(DATABASE_URL="postgres://user:pass@neon.tech/kumbhflow")
    assert s.DATABASE_URL.startswith("postgresql+asyncpg://")

    s2 = Settings(DATABASE_URL="postgresql://user:pass@neon.tech/kumbhflow")
    assert s2.DATABASE_URL.startswith("postgresql+asyncpg://")

    s3 = Settings(DATABASE_URL="postgresql+asyncpg://user:pass@neon.tech/kumbhflow")
    assert s3.DATABASE_URL.startswith("postgresql+asyncpg://")


def test_seed_dataset_integrity():
    """Verify realistic Prayagraj coordinates, capacities, and polygon completeness."""
    assert len(KUMBH_ZONES_SEED) >= 10
    assert len(KUMBH_CORRIDORS_SEED) >= 12

    zone_ids = set()
    for z in KUMBH_ZONES_SEED:
        assert z["id"] not in zone_ids, f"Duplicate zone id {z['id']}"
        zone_ids.add(z["id"])
        # Check safe and critical density rules
        expected_safe = int(z["area_sq_meters"] * 2.0)
        expected_critical = int(z["area_sq_meters"] * 4.0)
        assert z["safe_capacity"] == expected_safe
        assert z["critical_capacity"] == expected_critical
        assert z["centroid_wkt"].startswith("POINT(")
        assert z["boundary_wkt"].startswith("POLYGON((")

    for c in KUMBH_CORRIDORS_SEED:
        assert c["source_zone_id"] in zone_ids, f"Unknown source zone {c['source_zone_id']}"
        assert c["target_zone_id"] in zone_ids, f"Unknown target zone {c['target_zone_id']}"
        assert c["length_meters"] > 0
        assert c["width_meters"] > 0
        assert c["path_wkt"].startswith("LINESTRING(")


def test_networkx_graph_connectivity_and_routing():
    """Build graph from seed and verify traversal from station to holy ghats."""
    service = KumbhGraphService()
    
    # Instantiate mock Zone and Corridor ORMs
    zones = []
    for z in KUMBH_ZONES_SEED:
        zone = Zone(
            id=z["id"],
            name=z["name"],
            zone_type=z["zone_type"],
            area_sq_meters=z["area_sq_meters"],
            safe_capacity=z["safe_capacity"],
            critical_capacity=z["critical_capacity"],
            centroid=WKTElement(z["centroid_wkt"], srid=4326),
            boundary=WKTElement(z["boundary_wkt"], srid=4326),
        )
        zones.append(zone)

    corridors = []
    for c in KUMBH_CORRIDORS_SEED:
        corridor = Corridor(
            id=c["id"],
            name=c["name"],
            source_zone_id=c["source_zone_id"],
            target_zone_id=c["target_zone_id"],
            length_meters=c["length_meters"],
            width_meters=c["width_meters"],
            max_flow_per_min=c["max_flow_per_min"],
            is_bidirectional=c["is_bidirectional"],
            is_emergency_corridor=c["is_emergency_corridor"],
            path_geom=WKTElement(c["path_wkt"], srid=4326),
        )
        corridors.append(corridor)

    graph = service.build_graph_from_entities(zones, corridors)
    assert graph.number_of_nodes() == len(KUMBH_ZONES_SEED)
    assert graph.number_of_edges() >= len(KUMBH_CORRIDORS_SEED)

    # Test route from Prayagraj Junction to Sangam Nose
    route = service.find_safest_evacuation_path("TRANSIT_PRAYAGRAJ_JN", "GHAT_SANGAM_NOSE")
    assert route is not None
    assert route["path"][0] == "TRANSIT_PRAYAGRAJ_JN"
    assert route["path"][-1] == "GHAT_SANGAM_NOSE"
    assert "HOLDING_PARADE_GROUND" in route["path"]
    assert "BRIDGE_PONTOON_1" in route["path"]

    # Test route from Sangam Nose to Arail Ghat (Escape via Pontoon Bridge 2)
    egress_route = service.find_safest_evacuation_path("GHAT_SANGAM_NOSE", "GHAT_ARAIL_GHAT")
    assert egress_route is not None
    assert egress_route["path"] == ["GHAT_SANGAM_NOSE", "BRIDGE_PONTOON_2", "GHAT_ARAIL_GHAT"]


def test_geojson_serialization_for_leaflet():
    """Verify ORM models serialize cleanly to standard GeoJSON FeatureCollections."""
    sample_zone_data = KUMBH_ZONES_SEED[0]
    zone = Zone(
        id=sample_zone_data["id"],
        name=sample_zone_data["name"],
        zone_type=sample_zone_data["zone_type"],
        area_sq_meters=sample_zone_data["area_sq_meters"],
        safe_capacity=sample_zone_data["safe_capacity"],
        critical_capacity=sample_zone_data["critical_capacity"],
        centroid=WKTElement(sample_zone_data["centroid_wkt"], srid=4326),
        boundary=WKTElement(sample_zone_data["boundary_wkt"], srid=4326),
    )

    feature = zone_orm_to_geojson(zone, headcount=25000, density_psm=0.71, risk_status=RiskStatus.GREEN)
    assert feature.type == "Feature"
    assert feature.geometry.type == "Polygon"
    assert feature.properties.id == sample_zone_data["id"]
    assert feature.properties.safe_capacity == sample_zone_data["safe_capacity"]
    assert feature.properties.current_headcount == 25000

    collection = ZoneFeatureCollection(features=[feature])
    json_str = collection.model_dump_json()
    assert '"type":"FeatureCollection"' in json_str
    assert '"type":"Polygon"' in json_str


def test_sql_migration_file_exists():
    """Verify migration SQL file exists and contains essential PostGIS commands."""
    migration_path = os.path.join(
        os.path.dirname(__file__), "..", "migrations", "001_init_spatial_schema.sql"
    )
    assert os.path.exists(migration_path)
    with open(migration_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "CREATE EXTENSION IF NOT EXISTS \"postgis\";" in content
    assert "CREATE TABLE IF NOT EXISTS zones" in content
    assert "CREATE TABLE IF NOT EXISTS corridors" in content
    assert "CREATE TABLE IF NOT EXISTS telemetry_snapshots" in content
    assert "idx_zones_boundary_gist" in content
    assert "idx_corridors_path_geom_gist" in content
