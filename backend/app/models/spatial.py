import enum
import uuid
from datetime import datetime
from typing import List, Optional, Any
from sqlalchemy import (
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    Enum as SQLEnum,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.core.database import Base


class ZoneType(str, enum.Enum):
    """Enumeration of physical zone categories in Kumbh Mela."""
    GHAT = "GHAT"
    TRANSIT_HUB = "TRANSIT_HUB"
    HOLDING_AREA = "HOLDING_AREA"
    INTERSECTION = "INTERSECTION"
    MEDICAL_CAMP = "MEDICAL_CAMP"


class RiskStatus(str, enum.Enum):
    """Real-time stampede risk level classification."""
    GREEN = "GREEN"  # Safe density (<= 2.0 p/m^2)
    AMBER = "AMBER"  # Warning threshold (2.0 - 4.0 p/m^2)
    RED = "RED"      # Critical stampede threat (>= 4.0 p/m^2)


class Zone(Base):
    """
    Graph Node / Vertex (V) representing a distinct geospatial sector in Prayagraj.
    Calculates safety thresholds based on surface area:
      - safe_capacity: 2.0 persons/m^2
      - critical_capacity: 4.0 persons/m^2 (crowd turbulence & stampede risk)
    """
    __tablename__ = "zones"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    zone_type: Mapped[ZoneType] = mapped_column(
        SQLEnum(ZoneType, name="zone_type_enum", native_enum=True),
        nullable=False,
        index=True,
    )
    area_sq_meters: Mapped[float] = mapped_column(Float, nullable=False)
    safe_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    critical_capacity: Mapped[int] = mapped_column(Integer, nullable=False)

    # PostGIS Spatial Geometries (WGS84 EPSG:4326)
    centroid: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    boundary: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POLYGON", srid=4326, spatial_index=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Graph Topology Relationships
    outgoing_corridors: Mapped[List["Corridor"]] = relationship(
        "Corridor",
        foreign_keys="[Corridor.source_zone_id]",
        back_populates="source_zone",
        cascade="all, delete-orphan",
    )
    incoming_corridors: Mapped[List["Corridor"]] = relationship(
        "Corridor",
        foreign_keys="[Corridor.target_zone_id]",
        back_populates="target_zone",
        cascade="all, delete-orphan",
    )
    telemetry_snapshots: Mapped[List["TelemetrySnapshot"]] = relationship(
        "TelemetrySnapshot",
        back_populates="zone",
        cascade="all, delete-orphan",
        order_by="desc(TelemetrySnapshot.recorded_at)",
    )

    def __repr__(self) -> str:
        return f"<Zone(id='{self.id}', name='{self.name}', type='{self.zone_type.value}')>"


class Corridor(Base):
    """
    Graph Directed Edge (E) representing pathways, pontoon bridges, and arterial roads
    between zones. Includes flow throughput capacities and emergency evacuation tags.
    """
    __tablename__ = "corridors"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_zone_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_zone_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    length_meters: Mapped[float] = mapped_column(Float, nullable=False)
    width_meters: Mapped[float] = mapped_column(Float, nullable=False)
    max_flow_per_min: Mapped[int] = mapped_column(Integer, nullable=False)
    is_bidirectional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_emergency_corridor: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
    )

    # PostGIS LineString geometry tracing the road/bridge path (WGS84 EPSG:4326)
    path_geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="LINESTRING", srid=4326, spatial_index=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    source_zone: Mapped["Zone"] = relationship(
        "Zone",
        foreign_keys=[source_zone_id],
        back_populates="outgoing_corridors",
    )
    target_zone: Mapped["Zone"] = relationship(
        "Zone",
        foreign_keys=[target_zone_id],
        back_populates="incoming_corridors",
    )

    def __repr__(self) -> str:
        return f"<Corridor(id='{self.id}', from='{self.source_zone_id}', to='{self.target_zone_id}')>"


class TelemetrySnapshot(Base):
    """
    Time-series record tracking crowd count, live density, inflow/outflow velocity,
    and stampede risk state for a specific zone at a discrete point in time.
    """
    __tablename__ = "telemetry_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    zone_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    headcount: Mapped[int] = mapped_column(Integer, nullable=False)
    density_psm: Mapped[float] = mapped_column(Float, nullable=False)
    inflow_rate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outflow_rate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    risk_status: Mapped[RiskStatus] = mapped_column(
        SQLEnum(RiskStatus, name="risk_status_enum", native_enum=True),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    # Relationships
    zone: Mapped["Zone"] = relationship(
        "Zone",
        back_populates="telemetry_snapshots",
    )

    def __repr__(self) -> str:
        return (
            f"<TelemetrySnapshot(zone='{self.zone_id}', density={self.density_psm:.2f} p/m2, "
            f"risk='{self.risk_status.value}', at='{self.recorded_at}')>"
        )


class IncidentLog(Base):
    """
    Automated stampede threshold breach and operational incident audit log.
    Persisted to PostgreSQL cold storage for post-event forensic replay.
    """
    __tablename__ = "incident_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    zone_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    severity: Mapped[str] = mapped_column(String(32), default="CRITICAL_WARNING", nullable=False)
    current_density: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_density_15m: Mapped[float] = mapped_column(Float, nullable=False)
    playbook_action: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    def __repr__(self) -> str:
        return f"<IncidentLog(zone='{self.zone_id}', severity='{self.severity}', predicted={self.predicted_density_15m:.2f})>"

