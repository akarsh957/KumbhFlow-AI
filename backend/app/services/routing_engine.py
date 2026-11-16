import logging
import math
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import networkx as nx

from app.models.spatial import RiskStatus, ZoneType
from app.schemas.prediction import ActionCategory
from app.schemas.routing import (
    EvacuationPathDetail,
    EvacuationRoutingResponse,
    CrowdManagementPrescription,
    PrescriptionsResponse,
)
from app.services.graph_service import graph_manager
from app.services.telemetry_service import telemetry_service
from app.seed.seed_data import KUMBH_ZONES_SEED

logger = logging.getLogger("kumbhflow.routing_engine")

SAFE_HAVEN_ZONES = [
    "HOLDING_PARADE_GROUND",
    "HOLDING_SECTOR_3_ENCLOSURE",
    "GHAT_ARAIL_GHAT",
    "GHAT_RAM_GHAT",
    "TRANSIT_PRAYAGRAJ_JN",
]


class DynamicRoutingEngine:
    """
    Multi-objective dynamic routing & tactical crowd management engine.
    Computes optimal evacuation routes avoiding congested choke points,
    evaluates alternative escape corridors, and generates prescriptive field orders.
    """

    def __init__(self) -> None:
        pass

    def _get_zone_name(self, zone_id: str) -> str:
        """Lookup human-readable zone name."""
        if zone_id in graph_manager.graph.nodes:
            return graph_manager.graph.nodes[zone_id].get("name", zone_id)
        for z in KUMBH_ZONES_SEED:
            if z["id"] == zone_id:
                return z["name"]
        return zone_id

    def evaluate_path(
        self,
        path_nodes: List[str],
        allow_emergency: bool = True,
    ) -> Optional[EvacuationPathDetail]:
        """
        Calculates physical distance, travel time, bottleneck density,
        and safety score for a candidate evacuation node sequence.
        """
        if len(path_nodes) < 2:
            return None

        total_distance = 0.0
        total_time_seconds = 0.0
        max_density = 0.0
        corridors: List[str] = []
        has_emergency = False

        for i in range(len(path_nodes) - 1):
            u, v = path_nodes[i], path_nodes[i + 1]
            if not graph_manager.graph.has_edge(u, v):
                return None

            edge_data = graph_manager.graph[u][v]
            length = edge_data.get("length_meters", 100.0)
            corridor_id = edge_data.get("corridor_id", f"{u}->{v}")
            is_emerg = edge_data.get("is_emergency_corridor", False)
            if is_emerg:
                has_emergency = True
                if not allow_emergency:
                    return None

            corridors.append(corridor_id)
            total_distance += length

            # Node density & Weidmann speed along target node v
            target_data = graph_manager.graph.nodes.get(v, {})
            v_density = target_data.get("density_psm", 0.8)
            max_density = max(max_density, v_density)

            # Walking speed: exponential decay from 1.35 down to 0.18 m/s
            speed = max(0.18, 1.35 * math.exp(-0.45 * v_density))
            total_time_seconds += (length / speed)

        # Safety Score in [0.0, 100.0]:
        # Penalizes high maximum density and long traversal times
        density_penalty = min(60.0, (max_density / 4.0) * 50.0)
        time_penalty = min(30.0, (total_time_seconds / 600.0) * 20.0)
        safety_score = max(5.0, round(100.0 - density_penalty - time_penalty, 1))

        return EvacuationPathDetail(
            path_id=f"PATH-{uuid.uuid4().hex[:6].upper()}",
            path_nodes=path_nodes,
            path_node_names=[self._get_zone_name(nid) for nid in path_nodes],
            corridors_traversed=corridors,
            total_distance_meters=round(total_distance, 1),
            estimated_egress_time_mins=round(total_time_seconds / 60.0, 1),
            max_density_along_path=round(max_density, 2),
            safety_score=safety_score,
            is_emergency_corridor_used=has_emergency,
        )

    def find_evacuation_routes(
        self,
        source_zone_id: str,
        target_zone_id: Optional[str] = None,
        evacuee_count: int = 2000,
        allow_emergency_corridors: bool = True,
    ) -> EvacuationRoutingResponse:
        """
        Finds primary lowest-impedance evacuation route and calculates distinct
        alternative detour paths using dynamic graph weights.
        """
        graph = graph_manager.graph
        if source_zone_id not in graph:
            raise ValueError(f"Source zone '{source_zone_id}' not found in spatial graph.")

        # If target not specified, pick the closest safe haven by weighted graph distance
        target = target_zone_id
        if not target:
            best_target = None
            min_dist = float("inf")
            for haven in SAFE_HAVEN_ZONES:
                if haven == source_zone_id:
                    continue
                if haven in graph and nx.has_path(graph, source_zone_id, haven):
                    dist = nx.shortest_path_length(graph, source_zone_id, haven, weight="weight")
                    if dist < min_dist:
                        min_dist = dist
                        best_target = haven
            target = best_target or "HOLDING_PARADE_GROUND"

        if not nx.has_path(graph, source_zone_id, target):
            raise ValueError(f"No viable graph evacuation path from '{source_zone_id}' to '{target}'.")

        # 1. Primary Route (Weighted Shortest Path)
        primary_nodes = nx.shortest_path(graph, source=source_zone_id, target=target, weight="weight")
        primary_detail = self.evaluate_path(primary_nodes, allow_emergency=allow_emergency_corridors)
        if not primary_detail:
            raise RuntimeError("Failed to evaluate primary evacuation path metrics.")

        # 2. Alternative Detour Routes (Yen's K-Shortest Paths or Target Alternatives)
        alternatives: List[EvacuationPathDetail] = []
        seen_paths = {tuple(primary_nodes)}

        # Try to find an alternative to the same target by penalizing primary edges
        try:
            # Generate top 3 paths to target
            k_paths = list(nx.shortest_simple_paths(graph, source_zone_id, target, weight="weight"))
            for p in k_paths[1:4]:
                if tuple(p) not in seen_paths:
                    seen_paths.add(tuple(p))
                    alt_eval = self.evaluate_path(p, allow_emergency=allow_emergency_corridors)
                    if alt_eval:
                        alternatives.append(alt_eval)
        except Exception:
            pass

        # Also search paths to a secondary safe haven if few alternatives exist
        if len(alternatives) == 0:
            for secondary_haven in SAFE_HAVEN_ZONES:
                if secondary_haven not in [source_zone_id, target] and secondary_haven in graph:
                    if nx.has_path(graph, source_zone_id, secondary_haven):
                        sec_nodes = nx.shortest_path(graph, source_zone_id, secondary_haven, weight="weight")
                        if tuple(sec_nodes) not in seen_paths:
                            seen_paths.add(tuple(sec_nodes))
                            alt_eval = self.evaluate_path(sec_nodes, allow_emergency=allow_emergency_corridors)
                            if alt_eval:
                                alternatives.append(alt_eval)
                                break

        # 3. Flow Split Recommendation (e.g. 65% primary, 35% alternative)
        splits: Dict[str, float] = {}
        if alternatives:
            splits[primary_detail.path_id] = 0.65
            alt_share = round(0.35 / len(alternatives), 2)
            for a in alternatives:
                splits[a.path_id] = alt_share
        else:
            splits[primary_detail.path_id] = 1.0

        return EvacuationRoutingResponse(
            timestamp=datetime.utcnow(),
            source_zone_id=source_zone_id,
            target_zone_id=target,
            source_name=self._get_zone_name(source_zone_id),
            target_name=self._get_zone_name(target),
            primary_evacuation_path=primary_detail,
            alternative_detour_paths=alternatives,
            flow_split_recommendation=splits,
        )

    # -------------------------------------------------------------------------
    # Crowd Management Prescriptions (Actionable Dispatch Orders)
    # -------------------------------------------------------------------------

    async def generate_prescriptions(self) -> PrescriptionsResponse:
        """
        Analyzes live crowd densities, bottlenecks, and choke-points to generate
        prescriptive orders for ground police and security forces.
        """
        live_states = await telemetry_service.get_live_states()
        prescriptions: List[CrowdManagementPrescription] = []
        choke_points: List[str] = []

        for zid, state in live_states.items():
            density = state.density_psm
            net_flow = state.net_flow_rate

            # 1. Critical Stampede Emergency Intervention (RED / >=4.0 p/m^2)
            if density >= 4.0:
                choke_points.append(zid)
                prescriptions.append(
                    CrowdManagementPrescription(
                        prescription_id=f"RX-{uuid.uuid4().hex[:6].upper()}",
                        target_zone_id=zid,
                        category=ActionCategory.CROWD_DIVERSION,
                        priority="IMMEDIATE",
                        title=f"Emergency Evacuation & Inflow Halt at {state.name}",
                        instruction=(
                            f"Immediately close all inbound barricades feeding into {state.name}. "
                            "Direct existing crowd outward via designated one-way escape routes."
                        ),
                        rationale=f"Density reached dangerous critical crush level ({density:.2f} p/m2 >= 4.0 threshold).",
                        estimated_density_reduction_pct=35.0,
                    )
                )

                # Open emergency medical corridor if near medical camp
                prescriptions.append(
                    CrowdManagementPrescription(
                        prescription_id=f"RX-{uuid.uuid4().hex[:6].upper()}",
                        target_zone_id="CAMP_SECTOR_4_MEDICAL",
                        corridor_id="CORR_PARADE_TO_MEDICAL",
                        category=ActionCategory.MEDICAL_DISPATCH,
                        priority="IMMEDIATE",
                        title="Deploy Rapid Triage Team",
                        instruction="Clear emergency corridor CORR_PARADE_TO_MEDICAL for ambulance and paramedic access.",
                        rationale=f"Severe crush injury risk in sector {state.name}.",
                        estimated_density_reduction_pct=0.0,
                    )
                )

            # 2. Sangam Nose Bathing Congestion (Royal Confluence)
            elif zid == "GHAT_SANGAM_NOSE" and density >= 2.5:
                choke_points.append(zid)
                prescriptions.append(
                    CrowdManagementPrescription(
                        prescription_id=f"RX-{uuid.uuid4().hex[:6].upper()}",
                        target_zone_id="INT_TRIVENI_MARG_CROSS",
                        corridor_id="CORR_TRIVENI_TO_RAM_GHAT",
                        category=ActionCategory.CROWD_DIVERSION,
                        priority="HIGH",
                        title="Divert 50% Pilgrims to Ram Ghat Northern Bank",
                        instruction=(
                            "At Triveni Marg Cross, redirect 50% of inbound pilgrims toward Ram Ghat "
                            "via corridor CORR_TRIVENI_TO_RAM_GHAT to relieve Sangam Nose."
                        ),
                        rationale=f"Sangam Nose density is {density:.2f} p/m2 and approaching bottleneck capacity.",
                        estimated_density_reduction_pct=22.0,
                    )
                )

            # 3. Funnel Choke Point: Kali Sadak Chowk
            elif zid == "INT_KALI_SADAK_CHOWK" and density >= 2.2 and net_flow > 0:
                choke_points.append(zid)
                prescriptions.append(
                    CrowdManagementPrescription(
                        prescription_id=f"RX-{uuid.uuid4().hex[:6].upper()}",
                        target_zone_id="HOLDING_PARADE_GROUND",
                        corridor_id="CORR_PARADE_TO_KALI_SADAK",
                        category=ActionCategory.HOLDING_ENCLOSURE,
                        priority="HIGH",
                        title="Hold Upstream Surge at Parade Ground",
                        instruction=(
                            "Engage holding barriers at Parade Ground buffer. Throttle outflow into Kali Sadak "
                            "by 40% for the next 15 minutes."
                        ),
                        rationale="Kali Sadak intersection is experiencing positive crowd accumulation and high turbulence.",
                        estimated_density_reduction_pct=18.0,
                    )
                )

            # 4. Pontoon Bridge Congestion
            elif zid.startswith("BRIDGE_PONTOON") and density >= 2.0:
                choke_points.append(zid)
                prescriptions.append(
                    CrowdManagementPrescription(
                        prescription_id=f"RX-{uuid.uuid4().hex[:6].upper()}",
                        target_zone_id=zid,
                        category=ActionCategory.PONTOON_REGULATION,
                        priority="HIGH",
                        title=f"Enforce Pulse-Batching on {state.name}",
                        instruction="Implement 200-person pulsed release batches across the bridge deck to prevent sway resonance and stampede.",
                        rationale=f"Pontoon bridge density is {density:.2f} p/m2.",
                        estimated_density_reduction_pct=15.0,
                    )
                )

        # Baseline preventative PA announcement if everything is calm
        if not prescriptions:
            prescriptions.append(
                CrowdManagementPrescription(
                    prescription_id=f"RX-{uuid.uuid4().hex[:6].upper()}",
                    target_zone_id="TRANSIT_PRAYAGRAJ_JN",
                    category=ActionCategory.PA_ANNOUNCEMENT,
                    priority="LOW",
                    title="Normal Operating Flow - Routine Guidance",
                    instruction="Maintain standard directional signage and announce uniform bathing access across all three ghats.",
                    rationale="All sectors operating within comfortable safe capacity (<2.0 p/m2).",
                    estimated_density_reduction_pct=0.0,
                )
            )

        critical_count = sum(1 for p in prescriptions if p.priority in ["HIGH", "IMMEDIATE"])

        return PrescriptionsResponse(
            timestamp=datetime.utcnow(),
            total_prescriptions=len(prescriptions),
            critical_interventions=critical_count,
            choke_points_detected=list(set(choke_points)),
            prescriptions=prescriptions,
        )


# Global singleton instance
routing_engine = DynamicRoutingEngine()
