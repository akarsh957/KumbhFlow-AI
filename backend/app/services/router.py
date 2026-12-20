"""
KumbhFlow AI v2.0 - Dynamic Weighted A* Routing Engine
Calculates congestion-penalized pilgrim paths and priority emergency corridors
with hard-lock barrier bypasses and gate-opening checklists.
"""

import logging
import math
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple, Literal
import networkx as nx
from shapely import wkt

from app.models.spatial import RiskStatus, ZoneType
from app.schemas.routing import (
    RouteCalculateRequest,
    RouteCalculateResponse,
    RouteOption,
    GateChecklistItem,
    EvacuationPathDetail,
)
from app.services.graph_service import graph_manager
from app.services.telemetry_service import telemetry_service
from app.seed.seed_data import KUMBH_ZONES_SEED, KUMBH_CORRIDORS_SEED

logger = logging.getLogger("kumbhflow.router")

CRITICAL_DENSITY_THRESHOLD = 4.0  # Stampede turbulence barrier in persons / m^2
FREE_WALKING_SPEED_MPS = 1.25     # Unimpeded pedestrian velocity in meters / second
EMERGENCY_SPEED_MPS = 5.50        # Rapid medical clearance velocity in meters / second

SECONDARY_SAFE_GHATS = [
    "GHAT_RAM_GHAT",
    "GHAT_ARAIL_GHAT",
    "HOLDING_PARADE_GROUND",
    "HOLDING_SECTOR_3_ENCLOSURE",
]


class KumbhRouter:
    """
    Dynamic Weighted Spatial Routing Engine for Prayagraj Sangam.
    Implements:
      1. Dynamic congestion penalty weight: W(e) = BaseTime * (1 + 2.5 * (Density / 4.0)^4)
      2. Hard-lock barriers (W(e) = infinity for zones >= 4.0 p/m^2)
      3. A* search with Euclidean heuristic
      4. Dual-mode routing: Pilgrim Path vs. Priority Emergency Clearance
      5. Sequenced Gate-Opening Checklist for field commanders
    """

    def __init__(self) -> None:
        pass

    def _resolve_zone_id(self, zone_id: str) -> str:
        """Resolves alias IDs like MED_CENTRAL_HOSPITAL to concrete seed zone IDs."""
        if zone_id == "MED_CENTRAL_HOSPITAL":
            return "CAMP_SECTOR_4_MEDICAL"
        return zone_id


    # -------------------------------------------------------------------------
    # Dynamic Edge Weight Calculation
    # -------------------------------------------------------------------------

    def compute_dynamic_weight(
        self,
        u: str,
        v: str,
        edge_data: Dict[str, Any],
        mode: str = "PILGRIM",
        hard_lock_choke_points: bool = True,
    ) -> float:
        """
        Calculates dynamic edge traversal cost:
          W(e) = BaseTravelTime(e) * (1 + 2.5 * (CurrentDensity / CriticalDensity)^4)
        If target zone density >= 4.0 p/m^2 (hard-lock barrier), sets W(e) = infinity for pilgrims.
        """
        length = float(edge_data.get("length_meters", 100.0))
        is_emergency = edge_data.get("is_emergency_corridor", False)

        # In PILGRIM mode, cannot traverse emergency-only spurs
        if mode == "PILGRIM" and is_emergency:
            return float("inf")

        # Speed estimation
        base_speed = EMERGENCY_SPEED_MPS if mode == "EMERGENCY" else FREE_WALKING_SPEED_MPS
        base_travel_time = length / base_speed

        # Look up current target node density
        G = graph_manager.graph
        v_data = G.nodes.get(v, {})
        current_density = float(v_data.get("density_psm", 0.85))

        # Hard-Lock Barrier Check for general pilgrims
        if hard_lock_choke_points and mode == "PILGRIM":
            if current_density >= CRITICAL_DENSITY_THRESHOLD:
                # Impassable stampede zone - force route around it
                return float("inf")

        # Congestion penalty exponent
        ratio = current_density / CRITICAL_DENSITY_THRESHOLD
        if mode == "EMERGENCY":
            # Emergency responders face lower slowdown due to sirens and priority clearance
            penalty = 1.0 + 0.8 * (ratio ** 2)
        else:
            penalty = 1.0 + 2.5 * (ratio ** 4)

        return base_travel_time * penalty

    # -------------------------------------------------------------------------
    # A* Spatial Heuristic
    # -------------------------------------------------------------------------

    def _heuristic(self, u: str, v: str) -> float:
        """
        Admissible Euclidean distance heuristic divided by maximum possible walking speed.
        Ensures A* remains optimal while pruning search tree exploration.
        """
        G = graph_manager.graph
        u_node = G.nodes.get(u, {})
        v_node = G.nodes.get(v, {})

        lat1, lon1 = u_node.get("lat", 25.43), u_node.get("lon", 81.88)
        lat2, lon2 = v_node.get("lat", 25.43), v_node.get("lon", 81.88)

        # Haversine distance in meters
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlam = math.radians(lon2 - lon1)

        a = (
            math.sin(dphi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        distance_meters = 6371000.0 * c

        return distance_meters / (FREE_WALKING_SPEED_MPS * 1.5)

    # -------------------------------------------------------------------------
    # Route Geometry & Instructions Formatter
    # -------------------------------------------------------------------------

    def _extract_corridor_geometry(self, u: str, v: str) -> List[List[float]]:
        """
        Extracts ordered [lat, lon] polyline vertices for an edge (u -> v),
        handling reversed traversal on undirected fallback paths.
        """
        G = graph_manager.graph
        is_reversed = False
        edge_data = G.get_edge_data(u, v)
        if edge_data is None:
            edge_data = G.get_edge_data(v, u) or {}
            is_reversed = True
        corr_id = edge_data.get("corridor_id", "")

        # Check seed definition for explicit LineString geometry
        for c in KUMBH_CORRIDORS_SEED:
            if c["id"] == corr_id or f"{c['id']}_REV" == corr_id:
                try:
                    geom = wkt.loads(c["path_wkt"])
                    coords = list(geom.coords)
                    # Coordinates in WKT are (lon, lat); Leaflet requires [lat, lon]
                    polyline = [[float(pt[1]), float(pt[0])] for pt in coords]
                    if corr_id.endswith("_REV") or is_reversed:
                        polyline.reverse()
                    return polyline
                except Exception:
                    pass

        # Fallback to straight segment between node centroids
        u_node = G.nodes.get(u, {})
        v_node = G.nodes.get(v, {})
        u_lat, u_lon = u_node.get("lat", 25.4280), u_node.get("lon", 81.8850)
        v_lat, v_lon = v_node.get("lat", 25.4280), v_node.get("lon", 81.8850)
        return [[u_lat, u_lon], [v_lat, v_lon]]

    def _build_turn_instructions(self, path_nodes: List[str], mode: str) -> List[str]:
        """
        Constructs clear, actionable instructions for field units and pilgrim guides.
        """
        G = graph_manager.graph
        instructions: List[str] = []

        start_name = G.nodes.get(path_nodes[0], {}).get("name", path_nodes[0])
        instructions.append(f"Depart from {start_name}.")

        for i in range(len(path_nodes) - 1):
            u = path_nodes[i]
            v = path_nodes[i + 1]
            edge = G[u][v] if G.has_edge(u, v) else (G[v][u] if G.has_edge(v, u) else {})
            c_name = edge.get("name", f"Pathway connecting {u} to {v}")
            length = edge.get("length_meters", 100)
            v_name = G.nodes.get(v, {}).get("name", v)
            v_density = G.nodes.get(v, {}).get("density_psm", 0.8)

            if mode == "EMERGENCY":
                instructions.append(
                    f"Proceed via {c_name} ({length:.0f}m) toward {v_name} with priority vehicle clearance."
                )
            else:
                instructions.append(
                    f"Follow {c_name} for {length:.0f}m into {v_name} (Current Density: {v_density:.2f} p/m²)."
                )

        dest_name = G.nodes.get(path_nodes[-1], {}).get("name", path_nodes[-1])
        instructions.append(f"Arrive safely at destination: {dest_name}.")
        return instructions

    # -------------------------------------------------------------------------
    # Pilgrim Mode Dynamic Routing
    # -------------------------------------------------------------------------

    def get_pilgrim_route(
        self,
        source_zone_id: str,
        destination_zone_id: str,
    ) -> RouteCalculateResponse:
        """
        Calculates optimal pilgrim path balancing distance with live congestion penalty.
        If target zone is hard-locked (>= 4.0 p/m^2), steers pilgrims toward
        an underutilized secondary ghat (e.g. Ram Ghat or Arail Ghat).
        """
        resolved_src = self._resolve_zone_id(source_zone_id)
        resolved_dst = self._resolve_zone_id(destination_zone_id)
        G = graph_manager.graph

        if resolved_src not in G:
            raise ValueError(f"Origin zone '{source_zone_id}' not found in spatial graph.")
        if resolved_dst not in G:
            raise ValueError(f"Destination zone '{destination_zone_id}' not found in spatial graph.")

        # Check if destination itself is currently stampede-locked
        target_density = float(G.nodes[resolved_dst].get("density_psm", 0.85))
        effective_dest = resolved_dst
        advisory = None

        if target_density >= CRITICAL_DENSITY_THRESHOLD:
            # Find best secondary safe haven
            candidates = [g for g in SECONDARY_SAFE_GHATS if g in G and g != resolved_dst]
            best_haven = None
            lowest_dens = 999.0
            for haven in candidates:
                d = float(G.nodes[haven].get("density_psm", 1.0))
                if d < lowest_dens:
                    lowest_dens = d
                    best_haven = haven
            if best_haven:
                effective_dest = best_haven
                advisory = (
                    f"NOTICE: Primary destination '{G.nodes[resolved_dst].get('name', resolved_dst)}' "
                    f"has breached stampede safety capacity ({target_density:.2f} p/m²). "
                    f"Pilgrims are proactively rerouted to secondary buffer: '{G.nodes[effective_dest].get('name', effective_dest)}'."
                )

        # Build dynamic cost function for NetworkX A*
        def weight_func(u, v, d):
            return self.compute_dynamic_weight(u, v, d, mode="PILGRIM", hard_lock_choke_points=True)

        try:
            path = nx.astar_path(
                G,
                resolved_src,
                effective_dest,
                heuristic=self._heuristic,
                weight=weight_func,
            )
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            # If completely blocked by hard-locks, relax hard-lock barrier to find best possible route
            logger.warning("Hard-lock barrier prevented path; relaxing barrier to find minimum-risk path.")
            def relaxed_weight(u, v, d):
                return self.compute_dynamic_weight(u, v, d, mode="PILGRIM", hard_lock_choke_points=False)
            try:
                path = nx.shortest_path(G, resolved_src, effective_dest, weight=relaxed_weight)
            except (nx.NetworkXNoPath, nx.NodeNotFound):
                path = nx.shortest_path(G.to_undirected(), resolved_src, effective_dest, weight=relaxed_weight)

        return self._format_route_response(path, mode="PILGRIM", advisory=advisory)

    # -------------------------------------------------------------------------
    # Emergency Clearance Dynamic Corridor
    # -------------------------------------------------------------------------

    def get_emergency_corridor(
        self,
        target_zone_id: str,
        source_zone_id: str = "MED_CENTRAL_HOSPITAL",
    ) -> RouteCalculateResponse:
        """
        Computes the fastest emergency medical/police clearance path from MED_CENTRAL_HOSPITAL
        to the incident zone and generates a sequenced gate-opening checklist.
        """
        resolved_src = self._resolve_zone_id(source_zone_id)
        resolved_tgt = self._resolve_zone_id(target_zone_id)
        G = graph_manager.graph

        if resolved_src not in G:
            resolved_src = "CAMP_SECTOR_4_MEDICAL"
        if resolved_tgt not in G:
            raise ValueError(f"Target zone '{target_zone_id}' not found in spatial graph.")

        def emergency_weight(u, v, d):
            return self.compute_dynamic_weight(u, v, d, mode="EMERGENCY", hard_lock_choke_points=False)

        try:
            path = nx.shortest_path(G, resolved_src, resolved_tgt, weight=emergency_weight)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            # In emergency mode, evaluate undirected connectivity if directional gates need to be reversed
            undirected_G = G.to_undirected()
            path = nx.shortest_path(undirected_G, resolved_src, resolved_tgt, weight="weight")

        # Generate Sequenced Gate-Opening Checklist
        checklist: List[GateChecklistItem] = []
        for step_idx in range(len(path) - 1):
            u = path[step_idx]
            v = path[step_idx + 1]
            u_name = G.nodes.get(u, {}).get("name", u)
            v_name = G.nodes.get(v, {}).get("name", v)

            if step_idx == 0:
                checklist.append(
                    GateChecklistItem(
                        step=1,
                        location=f"{u_name} Emergency Gate",
                        action="OPEN_BARRIER_IMMEDIATE",
                        priority="IMMEDIATE",
                        notes="Clear medical exit ramp and alert sirens.",
                    )
                )

            checklist.append(
                GateChecklistItem(
                    step=step_idx + 2,
                    location=f"Transit corridor between {u_name} and {v_name}",
                    action="DEPLOY_ONE_WAY_CLEARANCE",
                    priority="HIGH" if step_idx < 2 else "MEDIUM",
                    notes="Direct oncoming pedestrian stream to lateral holding shoulders.",
                )
            )

        checklist.append(
            GateChecklistItem(
                step=len(path) + 1,
                location=f"{G.nodes.get(resolved_tgt, {}).get('name', resolved_tgt)} Perimeter",
                action="ESTABLISH_TRIAGE_PERIMETER",
                priority="IMMEDIATE",
                notes="Secure ambulance parking & initial patient evacuation cordon.",
            )
        )

        return self._format_route_response(
            path,
            mode="EMERGENCY",
            gate_checklist=checklist,
            advisory="PRIORITY_EMERGENCY_DISPATCH: All field gate barriers along this vector are ordered OPEN.",
        )

    # -------------------------------------------------------------------------
    # Response Serializer
    # -------------------------------------------------------------------------

    def _compute_route_metrics(
        self,
        path_nodes: List[str],
        mode: str,
    ) -> Dict[str, Any]:
        """Calculates distance, ETA, safety score, polyline, and turn instructions for a node path."""
        G = graph_manager.graph

        total_distance = 0.0
        total_time = 0.0
        max_density = 0.0
        corridors: List[str] = []
        polyline: List[List[float]] = []

        for i in range(len(path_nodes) - 1):
            u = path_nodes[i]
            v = path_nodes[i + 1]

            edge = G[u][v] if G.has_edge(u, v) else G[v][u]
            length = float(edge.get("length_meters", 100.0))
            corridor_id = edge.get("corridor_id", f"{u}->{v}")
            corridors.append(corridor_id)
            total_distance += length

            v_density = float(G.nodes.get(v, {}).get("density_psm", 0.8))
            max_density = max(max_density, v_density)

            speed = EMERGENCY_SPEED_MPS if mode == "EMERGENCY" else max(0.20, FREE_WALKING_SPEED_MPS * math.exp(-0.35 * v_density))
            total_time += (length / speed)

            segment_poly = self._extract_corridor_geometry(u, v)
            if polyline and segment_poly:
                polyline.extend(segment_poly[1:])
            else:
                polyline.extend(segment_poly)

        # Composite Safety Score (0 - 100)
        density_penalty = min(60.0, (max_density / 4.0) * 50.0)
        time_penalty = min(30.0, (total_time / 900.0) * 20.0)
        safety_score = max(5.0, round(100.0 - density_penalty - time_penalty, 1))

        node_names = [G.nodes.get(n, {}).get("name", n) for n in path_nodes]
        instructions = self._build_turn_instructions(path_nodes, mode)

        return {
            "ordered_nodes": path_nodes,
            "ordered_node_names": node_names,
            "total_distance_meters": round(total_distance, 1),
            "total_estimated_travel_time_seconds": round(total_time, 1),
            "estimated_travel_time_mins": round(total_time / 60.0, 1),
            "max_density_encountered": round(max_density, 2),
            "safety_score": safety_score,
            "turn_by_turn_instructions": instructions,
            "corridors_traversed": corridors,
            "leaflet_polyline": polyline,
        }

    def _find_alternative_routes(
        self,
        source_node: str,
        target_node: str,
        primary_path: List[str],
        mode: str,
        max_routes: int = 3,
    ) -> List[RouteOption]:
        """
        Finds up to `max_routes` distinct prioritized routes with unique colors.
        P1: Optimal primary route
        P2: Alternate detour penalizing primary edges
        P3: Contingency overflow route penalizing P1 & P2 edges
        """
        G = graph_manager.graph
        palette = (
            [
                (1, "P1 · Priority Clearance", "#EF4444"),
                (2, "P2 · Secondary Medical", "#F59E0B"),
                (3, "P3 · Backup Access", "#38BDF8"),
            ]
            if mode == "EMERGENCY"
            else [
                (1, "P1 · Safest Primary", "#06B6D4"),
                (2, "P2 · Alternate Detour", "#00D09C"),
                (3, "P3 · Overflow Bypass", "#A855F7"),
            ]
        )

        selected_paths: List[List[str]] = [primary_path]
        penalized_edges = set()

        def add_edges(path: List[str]) -> None:
            for i in range(len(path) - 1):
                penalized_edges.add((path[i], path[i + 1]))
                penalized_edges.add((path[i + 1], path[i]))

        add_edges(primary_path)

        # Search undirected graph for backup alternatives if directed graph is sparse
        search_graph = G if mode != "EMERGENCY" else G.to_undirected()
        for attempt in range(max_routes - 1):
            penalty_mult = 6.0 if attempt == 0 else 14.0

            def alt_weight(u, v, d):
                base = self.compute_dynamic_weight(
                    u, v, d, mode=mode, hard_lock_choke_points=False
                )
                if math.isinf(base):
                    base = float(d.get("length_meters", 200.0)) * 8.0
                if (u, v) in penalized_edges:
                    return base * penalty_mult
                return base

            candidate = None
            for candidate_graph in (G, G.to_undirected()):
                try:
                    p = nx.shortest_path(candidate_graph, source_node, target_node, weight=alt_weight)
                    if p not in selected_paths:
                        candidate = p
                        break
                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    continue

            if candidate:
                selected_paths.append(candidate)
                add_edges(candidate)
            else:
                # Fallback: try routing via an alternate intermediate hub to ensure distinct visual choice
                break

        options: List[RouteOption] = []
        for idx, p_nodes in enumerate(selected_paths[:max_routes]):
            rank, label, color = palette[idx]
            metrics = self._compute_route_metrics(p_nodes, mode)
            options.append(
                RouteOption(
                    priority_rank=rank,
                    priority_label=label,
                    color=color,
                    **metrics,
                )
            )
        return options

    def _format_route_response(
        self,
        path_nodes: List[str],
        mode: str,
        gate_checklist: Optional[List[GateChecklistItem]] = None,
        advisory: Optional[str] = None,
    ) -> RouteCalculateResponse:
        """Compiles graph traversal into full RouteCalculateResponse with alternative priorities."""
        G = graph_manager.graph
        metrics = self._compute_route_metrics(path_nodes, mode)
        alternatives = self._find_alternative_routes(
            path_nodes[0], path_nodes[-1], path_nodes, mode, max_routes=3
        )

        src_name = G.nodes.get(path_nodes[0], {}).get("name", path_nodes[0])
        dst_name = G.nodes.get(path_nodes[-1], {}).get("name", path_nodes[-1])

        return RouteCalculateResponse(
            mode=mode,
            source_id=path_nodes[0],
            destination_id=path_nodes[-1],
            source_name=src_name,
            destination_name=dst_name,
            ordered_nodes=metrics["ordered_nodes"],
            ordered_node_names=metrics["ordered_node_names"],
            total_distance_meters=metrics["total_distance_meters"],
            total_estimated_travel_time_seconds=metrics["total_estimated_travel_time_seconds"],
            estimated_travel_time_mins=metrics["estimated_travel_time_mins"],
            max_density_encountered=metrics["max_density_encountered"],
            safety_score=metrics["safety_score"],
            turn_by_turn_instructions=metrics["turn_by_turn_instructions"],
            corridors_traversed=metrics["corridors_traversed"],
            leaflet_polyline=metrics["leaflet_polyline"],
            alternative_routes=alternatives,
            gate_checklist=gate_checklist,
            advisory=advisory,
            timestamp=datetime.utcnow(),
        )

    def calculate_route(
        self,
        request: RouteCalculateRequest,
    ) -> RouteCalculateResponse:
        """Unified entry point for Pilgrim and Emergency routing requests."""
        if request.mode.upper() == "EMERGENCY":
            return self.get_emergency_corridor(
                target_zone_id=request.destination_id,
                source_zone_id=request.source_id,
            )
        else:
            return self.get_pilgrim_route(
                source_zone_id=request.source_id,
                destination_zone_id=request.destination_id,
            )


# Global singleton instance
kumbh_router = KumbhRouter()
