import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_async_db
from app.models.spatial import Zone, Corridor, TelemetrySnapshot, RiskStatus
from app.schemas.spatial import (
    ZoneFeatureCollection,
    CorridorFeatureCollection,
    KumbhSpatialOverview,
    zone_orm_to_geojson,
    corridor_orm_to_geojson,
    zone_seed_to_geojson,
    corridor_seed_to_geojson,
)
from app.services.graph_service import graph_service
from app.services.telemetry_service import telemetry_service
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED
from app.seed.kumbh_graph_seed import seed_spatial_graph

logger = logging.getLogger("kumbhflow.api.spatial")
router = APIRouter()


@router.get(
    "/zones",
    response_model=ZoneFeatureCollection,
    summary="Get all Kumbh zones as a GeoJSON FeatureCollection",
    description="Returns all physical zones/sectors formatted for direct rendering on Leaflet.js maps.",
)
async def get_zones_geojson(
    db: AsyncSession = Depends(get_async_db),
) -> ZoneFeatureCollection:
    """Fetch all zones and transform to RFC 7946 GeoJSON FeatureCollection."""
    features = []
    zones = []
    try:
        stmt = select(Zone).order_by(Zone.id)
        result = await db.execute(stmt)
        zones = list(result.scalars().all())
    except Exception as e:
        logger.debug(f"Database query skipped / unavailable: {e}")
        zones = []

    if zones:
        for zone in zones:
            # Check latest telemetry if available
            telemetry_stmt = (
                select(TelemetrySnapshot)
                .where(TelemetrySnapshot.zone_id == zone.id)
                .order_by(TelemetrySnapshot.recorded_at.desc())
                .limit(1)
            )
            t_res = await db.execute(telemetry_stmt)
            latest_t = t_res.scalar_one_or_none()

            headcount = latest_t.headcount if latest_t else 0
            density = latest_t.density_psm if latest_t else 0.0
            risk = latest_t.risk_status if latest_t else RiskStatus.GREEN

            feature = zone_orm_to_geojson(
                zone=zone,
                headcount=headcount,
                density_psm=density,
                risk_status=risk,
            )
            features.append(feature)
    else:
        # Fallback to seed dataset integrated with live telemetry state
        live_states = await telemetry_service.get_live_states()
        for z in KUMBH_ZONES_SEED:
            zid = z["id"]
            live_z = live_states.get(zid)
            headcount = live_z.headcount if live_z else int(z["area_sq_meters"] * 0.85)
            density = live_z.density_psm if live_z else 0.85
            risk = live_z.risk_status if live_z else RiskStatus.GREEN
            features.append(
                zone_seed_to_geojson(
                    z, headcount=headcount, density_psm=density, risk_status=risk
                )
            )

    return ZoneFeatureCollection(features=features)


@router.get(
    "/corridors",
    response_model=CorridorFeatureCollection,
    summary="Get all Kumbh corridors as a GeoJSON FeatureCollection",
    description="Returns all directed arterial corridors, pontoon bridges, and emergency routes.",
)
async def get_corridors_geojson(
    db: AsyncSession = Depends(get_async_db),
) -> CorridorFeatureCollection:
    """Fetch all corridors and transform to RFC 7946 GeoJSON FeatureCollection."""
    corridors = []
    try:
        stmt = select(Corridor).order_by(Corridor.id)
        result = await db.execute(stmt)
        corridors = list(result.scalars().all())
    except Exception as e:
        logger.debug(f"Database query skipped / unavailable: {e}")
        corridors = []

    if corridors:
        features = [corridor_orm_to_geojson(c) for c in corridors]
    else:
        features = [corridor_seed_to_geojson(c) for c in KUMBH_CORRIDORS_SEED]

    return CorridorFeatureCollection(features=features)


@router.get(
    "/overview",
    response_model=KumbhSpatialOverview,
    summary="Get consolidated spatial graph and network topology metrics",
)
async def get_spatial_overview(
    db: AsyncSession = Depends(get_async_db),
) -> KumbhSpatialOverview:
    """Returns combined zones, corridors, and in-memory graph metrics."""
    zones_collection = await get_zones_geojson(db)
    corridors_collection = await get_corridors_geojson(db)

    # Refresh in-memory graph if not initialized
    if not graph_service.is_initialized:
        try:
            stmt_z = select(Zone)
            res_z = await db.execute(stmt_z)
            stmt_c = select(Corridor)
            res_c = await db.execute(stmt_c)
            zones = list(res_z.scalars().all())
            corridors = list(res_c.scalars().all())
            if zones and corridors:
                graph_service.build_graph_from_entities(zones, corridors)
            else:
                graph_service.build_graph_from_seed()
        except Exception:
            graph_service.build_graph_from_seed()

    summary = graph_service.get_summary()

    return KumbhSpatialOverview(
        zones=zones_collection,
        corridors=corridors_collection,
        summary=summary,
    )


@router.get(
    "/route",
    summary="Calculate safest crowd-density weighted path between two zones",
)
async def get_safest_evacuation_route(
    source_id: str = Query(..., description="Starting Zone ID (e.g., TRANSIT_PRAYAGRAJ_JN)"),
    target_id: str = Query(..., description="Target Zone ID (e.g., GHAT_SANGAM_NOSE)"),
    db: AsyncSession = Depends(get_async_db),
) -> Dict[str, Any]:
    """Finds lowest congestion path across the Prayagraj Kumbh graph topology."""
    if not graph_service.is_initialized:
        try:
            stmt_z = select(Zone)
            res_z = await db.execute(stmt_z)
            stmt_c = select(Corridor)
            res_c = await db.execute(stmt_c)
            zones = list(res_z.scalars().all())
            corridors = list(res_c.scalars().all())
            if zones and corridors:
                graph_service.build_graph_from_entities(zones, corridors)
            else:
                graph_service.build_graph_from_seed()
        except Exception:
            graph_service.build_graph_from_seed()

    path_data = graph_service.find_safest_evacuation_path(source_id, target_id)
    if not path_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No viable path found between '{source_id}' and '{target_id}'",
        )
    return path_data
    if not path_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No viable path found between '{source_id}' and '{target_id}'",
        )
    return path_data


@router.post(
    "/seed",
    summary="Trigger database seeding of realistic Kumbh Mela spatial dataset",
)
async def trigger_spatial_seed(
    clear_existing: bool = Query(True, description="Whether to clear existing data before seeding"),
) -> Dict[str, Any]:
    """Executes the spatial database seeding routine asynchronously."""
    try:
        result = await seed_spatial_graph(clear_existing=clear_existing)
        return result
    except Exception as exc:
        logger.error(f"Seeding failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Seeding failed: {str(exc)}",
        )
