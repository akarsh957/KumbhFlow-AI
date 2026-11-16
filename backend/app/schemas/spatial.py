from datetime import datetime
from typing import List, Optional, Literal, Tuple, Union, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from shapely.geometry import mapping, shape
from shapely import wkt as shapely_wkt
from geoalchemy2.shape import to_shape
from geoalchemy2.elements import WKBElement, WKTElement

from app.models.spatial import ZoneType, RiskStatus, Zone, Corridor


# -----------------------------------------------------------------------------
# Base GeoJSON Geometry Primitives (RFC 7946)
# -----------------------------------------------------------------------------

class PointGeometry(BaseModel):
    """GeoJSON Point geometry [longitude, latitude]."""
    type: Literal["Point"] = "Point"
    coordinates: Tuple[float, float] = Field(
        ...,
        description="Coordinates in [longitude, latitude] format (EPSG:4326)"
    )


class PolygonGeometry(BaseModel):
    """GeoJSON Polygon geometry coordinates."""
    type: Literal["Polygon"] = "Polygon"
    coordinates: List[List[Tuple[float, float]]] = Field(
        ...,
        description="List of linear rings. First ring is exterior boundary in [lon, lat]."
    )


class LineStringGeometry(BaseModel):
    """GeoJSON LineString geometry coordinates."""
    type: Literal["LineString"] = "LineString"
    coordinates: List[Tuple[float, float]] = Field(
        ...,
        description="List of coordinate pairs [longitude, latitude] tracing path."
    )


# -----------------------------------------------------------------------------
# Zone Schemas (Graph Vertices V)
# -----------------------------------------------------------------------------

class ZoneProperties(BaseModel):
    """Zone metadata attributes for Leaflet tooltips & styling."""
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Unique zone identifier")
    name: str = Field(..., description="Human-readable zone name")
    zone_type: ZoneType = Field(..., description="Zone category")
    area_sq_meters: float = Field(..., description="Physical surface area in m^2")
    safe_capacity: int = Field(..., description="Comfortable capacity at 2.0 p/m^2")
    critical_capacity: int = Field(..., description="Stampede threshold at 4.0 p/m^2")
    centroid: Tuple[float, float] = Field(
        ...,
        description="Centroid point coordinates [longitude, latitude]"
    )
    current_headcount: Optional[int] = Field(0, description="Latest detected crowd count")
    current_density_psm: Optional[float] = Field(0.0, description="Current persons per m^2")
    current_risk_status: Optional[RiskStatus] = Field(RiskStatus.GREEN, description="Current risk level")


class ZoneFeature(BaseModel):
    """GeoJSON Feature representing a Zone Polygon."""
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: PolygonGeometry
    properties: ZoneProperties


class ZoneFeatureCollection(BaseModel):
    """Standard Leaflet.js-renderable GeoJSON FeatureCollection of all Kumbh Zones."""
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: List[ZoneFeature]


# -----------------------------------------------------------------------------
# Corridor Schemas (Graph Directed Edges E)
# -----------------------------------------------------------------------------

class CorridorProperties(BaseModel):
    """Corridor metadata attributes for flow rates, width, and routing."""
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Unique edge identifier")
    name: str = Field(..., description="Corridor pathway name")
    source_zone_id: str = Field(..., description="Origin zone ID")
    target_zone_id: str = Field(..., description="Destination zone ID")
    length_meters: float = Field(..., description="Physical path length in meters")
    width_meters: float = Field(..., description="Bottleneck path width in meters")
    max_flow_per_min: int = Field(..., description="Maximum throughput (persons/minute)")
    is_bidirectional: bool = Field(False, description="Whether corridor supports two-way flow")
    is_emergency_corridor: bool = Field(False, description="Reserved for emergency evacuation")
    current_flow_rate: Optional[int] = Field(0, description="Current estimated flow (p/min)")


class CorridorFeature(BaseModel):
    """GeoJSON Feature representing a Corridor LineString."""
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: LineStringGeometry
    properties: CorridorProperties


class CorridorFeatureCollection(BaseModel):
    """Standard Leaflet.js-renderable GeoJSON FeatureCollection of all Corridors."""
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: List[CorridorFeature]


# -----------------------------------------------------------------------------
# Telemetry Snapshot Schemas
# -----------------------------------------------------------------------------

class TelemetrySnapshotRead(BaseModel):
    """Pydantic representation of a time-series crowd snapshot."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    zone_id: str
    headcount: int
    density_psm: float
    inflow_rate: int
    outflow_rate: int
    risk_status: RiskStatus
    recorded_at: datetime


# -----------------------------------------------------------------------------
# Combined Graph Spatial Overview Response
# -----------------------------------------------------------------------------

class KumbhSpatialOverview(BaseModel):
    """Consolidated spatial graph response delivering nodes and edges together."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    zones: ZoneFeatureCollection
    corridors: CorridorFeatureCollection
    summary: Dict[str, Any] = Field(
        ...,
        description="Graph metrics: total_nodes, total_edges, safe_capacity_total, etc."
    )


# -----------------------------------------------------------------------------
# Geometry Helper Converters (GeoAlchemy2 -> GeoJSON)
# -----------------------------------------------------------------------------

def extract_geojson_geom(geom_attr: Any) -> Dict[str, Any]:
    """
    Safely extract GeoJSON dictionary from GeoAlchemy2 WKBElement, WKTElement,
    Shapely geometry object, or raw WKT string.
    """
    if isinstance(geom_attr, WKBElement):
        shapely_obj = to_shape(geom_attr)
        return mapping(shapely_obj)
    elif isinstance(geom_attr, WKTElement):
        shapely_obj = shapely_wkt.loads(str(geom_attr.data))
        return mapping(shapely_obj)
    elif isinstance(geom_attr, str):
        shapely_obj = shapely_wkt.loads(geom_attr)
        return mapping(shapely_obj)
    elif hasattr(geom_attr, "__geo_interface__"):
        return geom_attr.__geo_interface__
    elif isinstance(geom_attr, dict) and "type" in geom_attr:
        return geom_attr
    else:
        raise ValueError(f"Unsupported geometry type: {type(geom_attr)}")


def zone_orm_to_geojson(
    zone: Zone,
    headcount: int = 0,
    density_psm: float = 0.0,
    risk_status: RiskStatus = RiskStatus.GREEN,
) -> ZoneFeature:
    """
    Converts an SQLAlchemy Zone ORM instance into a valid RFC 7946 GeoJSON Feature.
    """
    # Centroid coordinate extraction
    centroid_geom = extract_geojson_geom(zone.centroid)
    c_coords = centroid_geom["coordinates"]
    centroid_tuple = (float(c_coords[0]), float(c_coords[1]))

    # Polygon geometry extraction
    poly_geom = extract_geojson_geom(zone.boundary)
    polygon_coordinates = [
        [(float(pt[0]), float(pt[1])) for pt in ring]
        for ring in poly_geom["coordinates"]
    ]

    properties = ZoneProperties(
        id=zone.id,
        name=zone.name,
        zone_type=zone.zone_type,
        area_sq_meters=zone.area_sq_meters,
        safe_capacity=zone.safe_capacity,
        critical_capacity=zone.critical_capacity,
        centroid=centroid_tuple,
        current_headcount=headcount,
        current_density_psm=round(density_psm, 2),
        current_risk_status=risk_status,
    )

    return ZoneFeature(
        id=zone.id,
        geometry=PolygonGeometry(coordinates=polygon_coordinates),
        properties=properties,
    )


def corridor_orm_to_geojson(
    corridor: Corridor,
    current_flow_rate: int = 0,
) -> CorridorFeature:
    """
    Converts an SQLAlchemy Corridor ORM instance into a valid RFC 7946 GeoJSON Feature.
    """
    line_geom = extract_geojson_geom(corridor.path_geom)
    line_coordinates = [
        (float(pt[0]), float(pt[1])) for pt in line_geom["coordinates"]
    ]

    properties = CorridorProperties(
        id=corridor.id,
        name=corridor.name,
        source_zone_id=corridor.source_zone_id,
        target_zone_id=corridor.target_zone_id,
        length_meters=corridor.length_meters,
        width_meters=corridor.width_meters,
        max_flow_per_min=corridor.max_flow_per_min,
        is_bidirectional=corridor.is_bidirectional,
        is_emergency_corridor=corridor.is_emergency_corridor,
        current_flow_rate=current_flow_rate,
    )

    return CorridorFeature(
        id=corridor.id,
        geometry=LineStringGeometry(coordinates=line_coordinates),
        properties=properties,
    )


def zone_seed_to_geojson(
    seed: Dict[str, Any],
    headcount: int = 0,
    density_psm: float = 0.0,
    risk_status: RiskStatus = RiskStatus.GREEN,
) -> ZoneFeature:
    """
    Converts a seed zone dictionary into a valid RFC 7946 GeoJSON Feature.
    """
    centroid_geom = extract_geojson_geom(seed["centroid_wkt"])
    c_coords = centroid_geom["coordinates"]
    centroid_tuple = (float(c_coords[0]), float(c_coords[1]))

    poly_geom = extract_geojson_geom(seed["boundary_wkt"])
    polygon_coordinates = [
        [(float(pt[0]), float(pt[1])) for pt in ring]
        for ring in poly_geom["coordinates"]
    ]

    z_type = seed["zone_type"]
    if isinstance(z_type, str):
        z_type = ZoneType(z_type)

    properties = ZoneProperties(
        id=seed["id"],
        name=seed["name"],
        zone_type=z_type,
        area_sq_meters=seed["area_sq_meters"],
        safe_capacity=seed["safe_capacity"],
        critical_capacity=seed["critical_capacity"],
        centroid=centroid_tuple,
        current_headcount=headcount,
        current_density_psm=round(density_psm, 2),
        current_risk_status=risk_status,
    )

    return ZoneFeature(
        id=seed["id"],
        geometry=PolygonGeometry(coordinates=polygon_coordinates),
        properties=properties,
    )


def corridor_seed_to_geojson(
    seed: Dict[str, Any],
    current_flow_rate: int = 0,
) -> CorridorFeature:
    """
    Converts a seed corridor dictionary into a valid RFC 7946 GeoJSON Feature.
    """
    line_geom = extract_geojson_geom(seed["path_wkt"])
    line_coordinates = [
        (float(pt[0]), float(pt[1])) for pt in line_geom["coordinates"]
    ]

    properties = CorridorProperties(
        id=seed["id"],
        name=seed["name"],
        source_zone_id=seed["source_zone_id"],
        target_zone_id=seed["target_zone_id"],
        length_meters=seed["length_meters"],
        width_meters=seed["width_meters"],
        max_flow_per_min=seed["max_flow_per_min"],
        is_bidirectional=seed.get("is_bidirectional", False),
        is_emergency_corridor=seed.get("is_emergency_corridor", False),
        current_flow_rate=current_flow_rate,
    )

    return CorridorFeature(
        id=seed["id"],
        geometry=LineStringGeometry(coordinates=line_coordinates),
        properties=properties,
    )
