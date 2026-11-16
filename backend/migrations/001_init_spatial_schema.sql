-- ============================================================================
-- KumbhFlow AI v2.0 - Migration 001: Spatial Schema Initialization
-- Target: PostgreSQL 16+ with PostGIS Extension (WGS84 EPSG:4326)
-- Description: Creates zones (nodes), corridors (edges), telemetry snapshots,
--              enums, and high-performance GIST spatial indexes.
-- ============================================================================

-- 1. Enable Required Spatial & UUID Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "postgis";

-- 2. Create Enumerated Types (Idempotent)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'zone_type_enum') THEN
        CREATE TYPE zone_type_enum AS ENUM (
            'GHAT',
            'TRANSIT_HUB',
            'HOLDING_AREA',
            'INTERSECTION',
            'MEDICAL_CAMP'
        );
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'risk_status_enum') THEN
        CREATE TYPE risk_status_enum AS ENUM (
            'GREEN',
            'AMBER',
            'RED'
        );
    END IF;
END $$;

-- 3. Zones Table (Graph Vertices V)
-- Represents physical geo-fenced sectors, bathing ghats, holding areas, and crossroads
CREATE TABLE IF NOT EXISTS zones (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    zone_type zone_type_enum NOT NULL,
    area_sq_meters DOUBLE PRECISION NOT NULL CHECK (area_sq_meters > 0),
    safe_capacity INTEGER NOT NULL CHECK (safe_capacity >= 0),
    critical_capacity INTEGER NOT NULL CHECK (critical_capacity >= safe_capacity),
    centroid GEOMETRY(Point, 4326) NOT NULL,
    boundary GEOMETRY(Polygon, 4326) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Corridors Table (Directed Graph Edges E)
-- Represents pontoon bridges, arterial roads, pathways, and emergency evacuation routes
CREATE TABLE IF NOT EXISTS corridors (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    source_zone_id VARCHAR(64) NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
    target_zone_id VARCHAR(64) NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
    length_meters DOUBLE PRECISION NOT NULL CHECK (length_meters > 0),
    width_meters DOUBLE PRECISION NOT NULL CHECK (width_meters > 0),
    max_flow_per_min INTEGER NOT NULL CHECK (max_flow_per_min > 0),
    is_bidirectional BOOLEAN NOT NULL DEFAULT FALSE,
    is_emergency_corridor BOOLEAN NOT NULL DEFAULT FALSE,
    path_geom GEOMETRY(LineString, 4326) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_different_zones CHECK (source_zone_id <> target_zone_id)
);

-- 5. Telemetry Snapshots Table
-- Historical time-series telemetry recording live density, ingress, outflow, and alert status
CREATE TABLE IF NOT EXISTS telemetry_snapshots (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    zone_id VARCHAR(64) NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
    headcount INTEGER NOT NULL CHECK (headcount >= 0),
    density_psm DOUBLE PRECISION NOT NULL CHECK (density_psm >= 0.0),
    inflow_rate INTEGER NOT NULL DEFAULT 0,
    outflow_rate INTEGER NOT NULL DEFAULT 0,
    risk_status risk_status_enum NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Spatial GIST Indexes
-- Essential for sub-millisecond bounding box lookups, spatial joins, and point-in-polygon queries
CREATE INDEX IF NOT EXISTS idx_zones_boundary_gist ON zones USING GIST (boundary);
CREATE INDEX IF NOT EXISTS idx_zones_centroid_gist ON zones USING GIST (centroid);
CREATE INDEX IF NOT EXISTS idx_corridors_path_geom_gist ON corridors USING GIST (path_geom);

-- 7. Relational & Time-Series B-Tree Indexes
CREATE INDEX IF NOT EXISTS idx_zones_type ON zones (zone_type);
CREATE INDEX IF NOT EXISTS idx_corridors_source ON corridors (source_zone_id);
CREATE INDEX IF NOT EXISTS idx_corridors_target ON corridors (target_zone_id);
CREATE INDEX IF NOT EXISTS idx_corridors_emergency ON corridors (is_emergency_corridor);
CREATE INDEX IF NOT EXISTS idx_telemetry_zone_recorded ON telemetry_snapshots (zone_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_telemetry_recorded_at ON telemetry_snapshots (recorded_at DESC);
