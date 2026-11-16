import asyncio
import logging
import sys
from typing import List, Dict, Any
from sqlalchemy import select, delete, text
from geoalchemy2.elements import WKTElement

from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine, check_database_health
from app.models.spatial import Zone, Corridor, TelemetrySnapshot, ZoneType, RiskStatus
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED
from app.services.graph_service import graph_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("kumbhflow.seed")


async def seed_spatial_graph(clear_existing: bool = True) -> Dict[str, Any]:
    """
    Executes the spatial database seed:
      1. Verifies PostGIS extension connectivity.
      2. Cleans existing records if requested.
      3. Inserts all 12 zones and 15 corridors with WGS84 geometries.
      4. Inserts baseline telemetry snapshots.
      5. Builds and verifies the in-memory NetworkX directed graph topology.
    """
    logger.info("Initiating KumbhFlow AI v2.0 Spatial Graph Seeding...")
    health = await check_database_health()

    if not health["database_connected"]:
        error_msg = f"Database connection failed: {health.get('error')}"
        logger.error(error_msg)
        raise ConnectionError(error_msg)

    if not health["postgis_enabled"]:
        error_msg = f"PostGIS extension is not installed or enabled: {health.get('error')}"
        logger.error(error_msg)
        raise RuntimeError(error_msg)

    async with AsyncSessionLocal() as session:
        try:
            if clear_existing:
                logger.info("Clearing previous seed data...")
                await session.execute(delete(TelemetrySnapshot))
                await session.execute(delete(Corridor))
                await session.execute(delete(Zone))
                await session.commit()

            # Insert Zones
            logger.info(f"Inserting {len(KUMBH_ZONES_SEED)} realistic Kumbh sectors...")
            zone_models: List[Zone] = []
            for z_data in KUMBH_ZONES_SEED:
                zone = Zone(
                    id=z_data["id"],
                    name=z_data["name"],
                    zone_type=z_data["zone_type"],
                    area_sq_meters=z_data["area_sq_meters"],
                    safe_capacity=z_data["safe_capacity"],
                    critical_capacity=z_data["critical_capacity"],
                    centroid=WKTElement(z_data["centroid_wkt"], srid=4326),
                    boundary=WKTElement(z_data["boundary_wkt"], srid=4326),
                )
                session.add(zone)
                zone_models.append(zone)

            await session.flush()

            # Insert Corridors
            logger.info(f"Inserting {len(KUMBH_CORRIDORS_SEED)} directed corridors & bridges...")
            corridor_models: List[Corridor] = []
            for c_data in KUMBH_CORRIDORS_SEED:
                corridor = Corridor(
                    id=c_data["id"],
                    name=c_data["name"],
                    source_zone_id=c_data["source_zone_id"],
                    target_zone_id=c_data["target_zone_id"],
                    length_meters=c_data["length_meters"],
                    width_meters=c_data["width_meters"],
                    max_flow_per_min=c_data["max_flow_per_min"],
                    is_bidirectional=c_data["is_bidirectional"],
                    is_emergency_corridor=c_data["is_emergency_corridor"],
                    path_geom=WKTElement(c_data["path_wkt"], srid=4326),
                )
                session.add(corridor)
                corridor_models.append(corridor)

            await session.flush()

            # Insert Baseline Telemetry Snapshots
            logger.info("Inserting baseline initial telemetry snapshots...")
            for z_data in KUMBH_ZONES_SEED:
                # Baseline 0.8 persons/m^2 (safe normal day)
                baseline_density = 0.8
                baseline_count = int(z_data["area_sq_meters"] * baseline_density)
                snapshot = TelemetrySnapshot(
                    zone_id=z_data["id"],
                    headcount=baseline_count,
                    density_psm=baseline_density,
                    inflow_rate=200,
                    outflow_rate=190,
                    risk_status=RiskStatus.GREEN,
                )
                session.add(snapshot)

            await session.commit()
            logger.info("Database commit completed successfully.")

            # Load into NetworkX Graph Service
            res_zones = await session.execute(select(Zone))
            persisted_zones = list(res_zones.scalars().all())

            res_corridors = await session.execute(select(Corridor))
            persisted_corridors = list(res_corridors.scalars().all())

            nx_graph = graph_service.build_graph_from_entities(
                persisted_zones, persisted_corridors
            )

            # Validate Evacuation Path
            evac_path = graph_service.find_safest_evacuation_path(
                "TRANSIT_PRAYAGRAJ_JN", "GHAT_SANGAM_NOSE"
            )

            summary = {
                "zones_inserted": len(persisted_zones),
                "corridors_inserted": len(persisted_corridors),
                "networkx_nodes": nx_graph.number_of_nodes(),
                "networkx_edges": nx_graph.number_of_edges(),
                "sample_inbound_path": evac_path,
                "status": "success",
            }

            logger.info(
                f"Seeding completed: {summary['zones_inserted']} zones, "
                f"{summary['corridors_inserted']} corridors. Sample path: {evac_path['path'] if evac_path else 'None'}"
            )
            return summary

        except Exception as e:
            await session.rollback()
            logger.error(f"Seeding error: {e}", exc_info=True)
            raise


if __name__ == "__main__":
    asyncio.run(seed_spatial_graph(clear_existing=True))
