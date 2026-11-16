import logging
from typing import Dict, List, Optional, Any, Tuple
import networkx as nx
from shapely.geometry import shape

from app.models.spatial import Zone, Corridor, RiskStatus
from app.schemas.spatial import extract_geojson_geom
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED

logger = logging.getLogger("kumbhflow.graph")


class KumbhGraphService:
    """
    In-memory spatial graph topology service powered by NetworkX.
    Represents sectors as vertices (V) and physical paths as directed edges (E).
    Supports dynamic weight recalculation based on crowd density, bottleneck detection,
    and stampede-prevention evacuation routing.
    """

    def __init__(self) -> None:
        self.graph: nx.DiGraph = nx.DiGraph()
        self.is_initialized: bool = False
        # Pre-seed graph topology on startup so simulator & routing work immediately
        self.build_graph_from_seed()

    def build_graph_from_seed(
        self,
        seed_zones: Optional[List[Dict[str, Any]]] = None,
        seed_corridors: Optional[List[Dict[str, Any]]] = None,
    ) -> nx.DiGraph:
        """
        Populate the directed graph from seed dataset definitions.
        Ensures offline & instant availability without waiting for external database queries.
        """
        zones = seed_zones or KUMBH_ZONES_SEED
        corridors = seed_corridors or KUMBH_CORRIDORS_SEED
        self.graph.clear()

        for z in zones:
            centroid_dict = extract_geojson_geom(z["centroid_wkt"])
            coords = centroid_dict["coordinates"]
            lon, lat = coords[0], coords[1]

            self.graph.add_node(
                z["id"],
                name=z["name"],
                zone_type=z["zone_type"].value if hasattr(z["zone_type"], "value") else str(z["zone_type"]),
                area_sq_meters=z["area_sq_meters"],
                safe_capacity=z["safe_capacity"],
                critical_capacity=z["critical_capacity"],
                lon=lon,
                lat=lat,
                density_psm=0.85,
                headcount=int(z["area_sq_meters"] * 0.85),
                risk_status=RiskStatus.GREEN.value,
            )

        for c in corridors:
            edge_attrs = {
                "corridor_id": c["id"],
                "name": c["name"],
                "length_meters": c["length_meters"],
                "width_meters": c["width_meters"],
                "max_flow_per_min": c["max_flow_per_min"],
                "is_bidirectional": c["is_bidirectional"],
                "is_emergency_corridor": c["is_emergency_corridor"],
                "weight": c["length_meters"],
                "bottleneck_multiplier": 1.0,
            }
            self.graph.add_edge(c["source_zone_id"], c["target_zone_id"], **edge_attrs)
            if c["is_bidirectional"]:
                rev_attrs = dict(edge_attrs)
                rev_attrs["corridor_id"] = f"{c['id']}_REV"
                self.graph.add_edge(c["target_zone_id"], c["source_zone_id"], **rev_attrs)

        self.is_initialized = True
        logger.info(
            f"KumbhFlow NetworkX graph pre-warmed from seed: {self.graph.number_of_nodes()} nodes, "
            f"{self.graph.number_of_edges()} edges."
        )
        return self.graph

    def build_graph_from_entities(
        self,
        zones: List[Zone],
        corridors: List[Corridor],
    ) -> nx.DiGraph:
        """
        Populate the directed graph from SQLAlchemy Zone and Corridor ORM objects.
        """
        self.graph.clear()

        # Add Nodes (Zones)
        for zone in zones:
            centroid_dict = extract_geojson_geom(zone.centroid)
            coords = centroid_dict["coordinates"]
            lon, lat = coords[0], coords[1]

            self.graph.add_node(
                zone.id,
                name=zone.name,
                zone_type=zone.zone_type.value if hasattr(zone.zone_type, "value") else str(zone.zone_type),
                area_sq_meters=zone.area_sq_meters,
                safe_capacity=zone.safe_capacity,
                critical_capacity=zone.critical_capacity,
                lon=lon,
                lat=lat,
                density_psm=0.0,
                headcount=0,
                risk_status=RiskStatus.GREEN.value,
            )

        # Add Directed Edges (Corridors)
        for corridor in corridors:
            edge_attrs = {
                "corridor_id": corridor.id,
                "name": corridor.name,
                "length_meters": corridor.length_meters,
                "width_meters": corridor.width_meters,
                "max_flow_per_min": corridor.max_flow_per_min,
                "is_bidirectional": corridor.is_bidirectional,
                "is_emergency_corridor": corridor.is_emergency_corridor,
                "weight": corridor.length_meters,  # Default physical distance weight
            }

            # Forward Edge: source -> target
            self.graph.add_edge(corridor.source_zone_id, corridor.target_zone_id, **edge_attrs)

            # Reverse Edge if marked bidirectional
            if corridor.is_bidirectional:
                rev_attrs = dict(edge_attrs)
                rev_attrs["corridor_id"] = f"{corridor.id}_REV"
                self.graph.add_edge(corridor.target_zone_id, corridor.source_zone_id, **rev_attrs)

        self.is_initialized = True
        logger.info(
            f"KumbhFlow NetworkX graph initialized with {self.graph.number_of_nodes()} nodes "
            f"and {self.graph.number_of_edges()} edges."
        )
        return self.graph

    def update_node_density(
        self,
        zone_id: str,
        headcount: int,
        density_psm: float,
        risk_status: RiskStatus,
    ) -> None:
        """
        Update the real-time crowd metrics of a node and penalize incoming edge weights
        if the zone is approaching critical stampede thresholds.
        """
        if zone_id not in self.graph:
            logger.warning(f"Zone {zone_id} not found in in-memory graph.")
            return

        node = self.graph.nodes[zone_id]
        node["headcount"] = headcount
        node["density_psm"] = density_psm
        node["risk_status"] = risk_status.value if hasattr(risk_status, "value") else str(risk_status)

        # Dynamic Edge Weight Cost Function:
        # Cost = length * (1 + (density / safe_capacity_density)^2)
        # Heavily disincentivizes routing more pilgrims into congested zones.
        density_penalty = max(1.0, (density_psm / 2.0) ** 2)

        for u, v in self.graph.in_edges(zone_id):
            base_length = self.graph[u][v].get("length_meters", 100.0)
            bottleneck_mul = self.graph[u][v].get("bottleneck_multiplier", 1.0)
            self.graph[u][v]["weight"] = base_length * density_penalty * bottleneck_mul

    def update_node_and_edge_weights(
        self,
        zone_id: str,
        headcount: int,
        density_psm: float,
        risk_status: RiskStatus,
        bottleneck_factor: float = 1.0,
    ) -> None:
        """
        Sub-second weight recalculation hook triggered on every telemetry ingest.
        Adjusts both node crowd metrics and incoming corridor impedance weights.
        """
        self.update_node_density(zone_id, headcount, density_psm, risk_status)

    def apply_corridor_blockage(self, corridor_id: str, flow_factor: float) -> bool:
        """
        Adjusts the effective throughput capacity of a corridor (e.g., bridge blockage)
        and scales its impedance weight.
        flow_factor = 0.1 means 90% reduction in throughput.
        """
        matched = False
        for u, v, data in self.graph.edges(data=True):
            if data.get("corridor_id") == corridor_id or data.get("corridor_id") == f"{corridor_id}_REV":
                data["bottleneck_multiplier"] = 1.0 / max(0.05, flow_factor)
                base_length = data.get("length_meters", 100.0)
                # Recalculate weight immediately
                target_density = self.graph.nodes[v].get("density_psm", 0.0)
                density_penalty = max(1.0, (target_density / 2.0) ** 2)
                data["weight"] = base_length * density_penalty * data["bottleneck_multiplier"]
                matched = True
        return matched

    def get_all_edge_weights(self) -> List[Dict[str, Any]]:
        """Returns all graph edges with their current dynamic routing weights."""
        edges_data = []
        for u, v, data in self.graph.edges(data=True):
            edges_data.append({
                "corridor_id": data.get("corridor_id"),
                "source": u,
                "target": v,
                "length_meters": data.get("length_meters"),
                "current_weight": round(data.get("weight", 0.0), 2),
                "is_emergency": data.get("is_emergency_corridor", False),
            })
        return edges_data

    def find_safest_evacuation_path(
        self,
        source_id: str,
        target_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Calculates the safest evacuation path between two zones, minimizing crowd resistance.
        """
        if source_id not in self.graph or target_id not in self.graph:
            return None

        try:
            path = nx.shortest_path(self.graph, source=source_id, target=target_id, weight="weight")
            total_distance = sum(
                self.graph[path[i]][path[i + 1]]["length_meters"]
                for i in range(len(path) - 1)
            )
            return {
                "source": source_id,
                "target": target_id,
                "path": path,
                "hops": len(path) - 1,
                "total_physical_meters": round(total_distance, 1),
            }
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

    def get_summary(self) -> Dict[str, Any]:
        """Returns topology statistics and safety capacity totals."""
        if not self.is_initialized or self.graph.number_of_nodes() == 0:
            return {
                "status": "uninitialized",
                "total_nodes": 0,
                "total_edges": 0,
            }

        total_safe_capacity = sum(
            attrs.get("safe_capacity", 0) for _, attrs in self.graph.nodes(data=True)
        )
        total_critical_capacity = sum(
            attrs.get("critical_capacity", 0) for _, attrs in self.graph.nodes(data=True)
        )
        total_area = sum(
            attrs.get("area_sq_meters", 0.0) for _, attrs in self.graph.nodes(data=True)
        )

        return {
            "status": "ready",
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "total_area_sq_meters": round(total_area, 2),
            "total_safe_capacity": total_safe_capacity,
            "total_critical_capacity": total_critical_capacity,
            "is_strongly_connected": nx.is_strongly_connected(self.graph),
            "is_weakly_connected": nx.is_weakly_connected(self.graph),
        }


# Global singleton instance
graph_service = KumbhGraphService()
KumbhGraphManager = KumbhGraphService
graph_manager = graph_service
