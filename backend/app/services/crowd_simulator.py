import asyncio
import logging
import math
import random
from datetime import datetime
from typing import Dict, List, Optional, Any

from app.schemas.telemetry import (
    SimulationScenario,
    ZoneTelemetryPayload,
    SensorSourceType,
    SimulatorStatusResponse,
)
from app.services.graph_service import graph_manager
from app.services.telemetry_service import telemetry_service
from app.seed.seed_data import KUMBH_ZONES_SEED

logger = logging.getLogger("kumbhflow.simulator")


class KumbhCrowdSimulator:
    """
    Physics-informed synthetic crowd engine advancing crowd dynamics across
    the Prayagraj Kumbh Mela spatial network every 3 seconds.
    Implements conservation of flow, Weidmann pedestrian velocity decay,
    and 4 operational scenario modes.
    """

    def __init__(self, tick_interval_sec: float = 3.0) -> None:
        self.tick_interval_sec: float = tick_interval_sec
        self.is_running: bool = False
        self._task: Optional[asyncio.Task] = None
        self.scenario: SimulationScenario = SimulationScenario.NORMAL_FLOW
        self.total_ticks: int = 0

        # State tracking: {zone_id: current_headcount}
        self.headcounts: Dict[str, float] = {}
        # Flow tracking for rate calculation: {zone_id: {"inflow": float, "outflow": float}}
        self.flows: Dict[str, Dict[str, float]] = {}

        # Corridor blockage tracking: {corridor_id: flow_factor}
        self.blocked_corridors: Dict[str, float] = {}
        # Smoothed external inflow state (mean-reverting drift for smooth transitions)
        self._current_ext_inflow: float = 750.0

        self._init_headcounts()

    def _init_headcounts(self) -> None:
        """Initialize all zones with a safe baseline density (~0.85 p/m^2)."""
        for z in KUMBH_ZONES_SEED:
            zid = z["id"]
            area = z["area_sq_meters"]
            # Start at ~0.8 to 0.9 p/m^2
            base_count = area * random.uniform(0.80, 0.90)
            self.headcounts[zid] = base_count
            self.flows[zid] = {"inflow": 250.0, "outflow": 240.0}

    def _calculate_walking_speed(self, density: float) -> float:
        """
        Calculates pedestrian walking velocity based on density (Greenshields / Weidmann).
        Normal free-flow: ~1.3 m/s.
        Approaching crush threshold (4.0 p/m^2): decays toward ~0.2 m/s.
        """
        safe_d = density if (math.isfinite(density) and density >= 0.0) else 0.0
        speed = 1.35 * math.exp(-0.45 * min(safe_d, 10.0))
        return max(0.18, min(1.4, round(speed, 3)))

    # -------------------------------------------------------------------------
    # Scenario Parameter Drivers
    # -------------------------------------------------------------------------

    def _get_external_inflow(self) -> float:
        """Returns smoothed pilgrims entering via TRANSIT_PRAYAGRAJ_JN per minute."""
        if self.scenario == SimulationScenario.NORMAL_FLOW:
            target = 750.0 + random.uniform(-45.0, 45.0)
        elif self.scenario == SimulationScenario.SHAHI_SNAN_SURGE:
            # 3.5x influx spike during Shahi Snan (smooth ramp)
            target = 3200.0 + random.uniform(-120.0, 120.0)
        elif self.scenario == SimulationScenario.PONTOON_BRIDGE_BLOCKAGE:
            # Steady influx continues while bridge is blocked downstream
            target = 1400.0 + random.uniform(-60.0, 60.0)
        elif self.scenario == SimulationScenario.EMERGENCY_EVACUATION:
            # External inflow halted completely
            target = 0.0
        else:
            target = 700.0

        # Exponential smoothing so inflow ramps smoothly instead of jumping
        self._current_ext_inflow = 0.78 * self._current_ext_inflow + 0.22 * target
        return max(0.0, self._current_ext_inflow)

    def _get_routing_split(self, source_zone: str, target_zone: str) -> float:
        """
        Dynamic flow probability split based on active scenario and congestion.
        """
        # From Parade Ground -> downstream
        if source_zone == "HOLDING_PARADE_GROUND":
            if self.scenario == SimulationScenario.SHAHI_SNAN_SURGE:
                # 85% funnel towards Kali Sadak, 15% diversion
                return 0.85 if target_zone == "INT_KALI_SADAK_CHOWK" else 0.15
            elif self.scenario == SimulationScenario.EMERGENCY_EVACUATION:
                # Dispersal toward bypasses
                return 0.30 if target_zone == "INT_KALI_SADAK_CHOWK" else 0.70

        # From Triveni Marg Crossroads -> Ghats
        if source_zone == "INT_TRIVENI_MARG_CROSS":
            if self.scenario == SimulationScenario.SHAHI_SNAN_SURGE:
                # Heavily biased (80%) towards Royal Sangam Nose
                if target_zone == "BRIDGE_PONTOON_1":
                    return 0.80
                elif target_zone == "GHAT_RAM_GHAT":
                    return 0.15
                else:
                    return 0.05
            elif self.scenario == SimulationScenario.PONTOON_BRIDGE_BLOCKAGE:
                # Reroute towards Ram Ghat when pontoon bridge is blocked
                if target_zone == "GHAT_RAM_GHAT":
                    return 0.65
                elif target_zone == "BRIDGE_PONTOON_1":
                    return 0.20
                else:
                    return 0.15
            elif self.scenario == SimulationScenario.EMERGENCY_EVACUATION:
                if target_zone == "GHAT_RAM_GHAT":
                    return 0.50
                return 0.25

        return 0.50

    # -------------------------------------------------------------------------
    # Physics Advancement Tick
    # -------------------------------------------------------------------------

    def step(self) -> List[ZoneTelemetryPayload]:
        """
        Executes a single physics step over the spatial graph (conservation of flow).
        """
        dt_minutes = self.tick_interval_sec / 60.0
        new_headcounts = dict(self.headcounts)
        step_inflows: Dict[str, float] = {zid: 0.0 for zid in self.headcounts}
        step_outflows: Dict[str, float] = {zid: 0.0 for zid in self.headcounts}

        # 1. External Spawning at Transit Hubs
        ext_inflow_rate = self._get_external_inflow()
        ext_spawn = ext_inflow_rate * dt_minutes
        new_headcounts["TRANSIT_PRAYAGRAJ_JN"] += ext_spawn
        step_inflows["TRANSIT_PRAYAGRAJ_JN"] += ext_inflow_rate

        # 2. Flow Transfer along Corridors (Directed Edges E)
        if graph_manager.is_initialized:
            for u, v, data in graph_manager.graph.edges(data=True):
                corridor_id = data.get("corridor_id", "")
                base_max_flow = float(data.get("max_flow_per_min", 1000))
                
                # Apply blockage factor if active
                blockage_factor = self.blocked_corridors.get(corridor_id, 1.0)
                max_flow_rate = base_max_flow * blockage_factor

                source_count = self.headcounts.get(u, 0.0)
                if source_count <= 50:
                    continue

                split_ratio = self._get_routing_split(u, v)
                target_demand = source_count * split_ratio * 0.12  # Transfer rate coefficient
                actual_flow_rate = min(max_flow_rate, target_demand)
                transfer_count = actual_flow_rate * dt_minutes

                # Prevent over-draining source
                transfer_count = min(source_count * 0.4, transfer_count)

                new_headcounts[u] = max(0.0, new_headcounts.get(u, 0.0) - transfer_count)
                new_headcounts[v] = new_headcounts.get(v, 0.0) + transfer_count

                step_outflows[u] = step_outflows.get(u, 0.0) + (transfer_count / dt_minutes)
                step_inflows[v] = step_inflows.get(v, 0.0) + (transfer_count / dt_minutes)


        # 3. Ritual Bathing Egress / Dispersal at Ghats
        ghat_drain_rates = {
            "GHAT_SANGAM_NOSE": 850.0 if self.scenario != SimulationScenario.PONTOON_BRIDGE_BLOCKAGE else 85.0,
            "GHAT_RAM_GHAT": 650.0,
            "GHAT_ARAIL_GHAT": 900.0,
        }
        for ghat_id, drain_rate in ghat_drain_rates.items():
            if ghat_id in new_headcounts and new_headcounts[ghat_id] > 200:
                drain_count = drain_rate * dt_minutes
                drain_count = min(new_headcounts[ghat_id] * 0.2, drain_count)
                new_headcounts[ghat_id] = max(0.0, new_headcounts[ghat_id] - drain_count)
                step_outflows[ghat_id] += (drain_count / dt_minutes)

        # Update persistent headcounts
        self.headcounts = new_headcounts
        for zid in self.headcounts:
            # Smooth rolling average flow rates
            self.flows[zid]["inflow"] = round(0.82 * self.flows[zid].get("inflow", 0.0) + 0.18 * step_inflows[zid], 1)
            self.flows[zid]["outflow"] = round(0.82 * self.flows[zid].get("outflow", 0.0) + 0.18 * step_outflows[zid], 1)

        self.total_ticks += 1

        # 4. Generate Telemetry Payloads
        payloads: List[ZoneTelemetryPayload] = []
        now = datetime.utcnow()

        for z in KUMBH_ZONES_SEED:
            zid = z["id"]
            raw_area = float(z.get("area_sq_meters", 10000.0) or 10000.0)
            area = raw_area if (math.isfinite(raw_area) and raw_area > 0.0) else 10000.0
            raw_count = float(self.headcounts.get(zid, 1000.0))
            if not math.isfinite(raw_count):
                raw_count = area * 0.85
            count = max(0, int(raw_count))
            density = count / area
            speed = self._calculate_walking_speed(density)

            payloads.append(
                ZoneTelemetryPayload(
                    zone_id=zid,
                    headcount=count,
                    inflow_per_min=max(0, int(self.flows[zid]["inflow"])),
                    outflow_per_min=max(0, int(self.flows[zid]["outflow"])),
                    avg_walking_speed_mps=speed,
                    source_sensor_type=SensorSourceType.SIMULATOR,
                    timestamp=now,
                )
            )

        return payloads

    # -------------------------------------------------------------------------
    # Background Loop Management
    # -------------------------------------------------------------------------

    async def start(self) -> None:
        """Start the background simulation loop safely (prevents duplicate tasks)."""
        if self.is_running and self._task and not self._task.done():
            return
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self.is_running = True
        self._task = asyncio.create_task(self._simulation_loop())
        logger.info(f"KumbhCrowdSimulator started (tick_interval={self.tick_interval_sec}s, mode={self.scenario.value}).")

    async def pause(self) -> None:
        """Pause the background simulation loop and await clean task cancellation."""
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        logger.info("KumbhCrowdSimulator paused.")

    async def resume(self) -> None:
        """Resume running the simulator."""
        if not self.is_running or not self._task or self._task.done():
            await self.start()

    def reset(self) -> None:
        """Reset headcounts, inflow drift, corridor blockages, and scenarios to baseline."""
        self.scenario = SimulationScenario.NORMAL_FLOW
        self.blocked_corridors.clear()
        self.total_ticks = 0
        self._current_ext_inflow = 750.0
        graph_manager.restore_all_corridors()
        self._init_headcounts()
        telemetry_service.active_scenario = SimulationScenario.NORMAL_FLOW
        logger.info("KumbhCrowdSimulator reset to initial state.")

    def set_scenario(self, scenario: SimulationScenario) -> None:
        """Switch simulation scenario dynamically at runtime without leaking prior blockages."""
        self.scenario = scenario
        telemetry_service.active_scenario = scenario

        # Always restore prior corridor blockages before applying the new scenario
        self.blocked_corridors.clear()
        graph_manager.restore_all_corridors()

        if scenario == SimulationScenario.PONTOON_BRIDGE_BLOCKAGE:
            # Drop Pontoon Bridge 2 capacity by 90%
            self.blocked_corridors["CORR_SANGAM_TO_PONTOON_2"] = 0.10
            self.blocked_corridors["CORR_PONTOON_2_TO_ARAIL"] = 0.10
            graph_manager.apply_corridor_blockage("CORR_SANGAM_TO_PONTOON_2", 0.10)
            graph_manager.apply_corridor_blockage("CORR_PONTOON_2_TO_ARAIL", 0.10)
            logger.warning("PONTOON_BRIDGE_BLOCKAGE active: Pontoon Bridge 2 throughput reduced by 90%!")

        logger.info(f"KumbhCrowdSimulator switched to scenario: {scenario.value}")

    def inject_surge(self, zone_id: str, count: int = 5000) -> int:
        """Inject an instantaneous crowd spike into a specific zone."""
        if zone_id in self.headcounts:
            self.headcounts[zone_id] += count
            self.flows[zone_id]["inflow"] += count * 0.5
            logger.warning(f"Injected sudden surge of +{count} pilgrims into {zone_id}!")
            return int(self.headcounts[zone_id])
        return 0

    def get_status(self) -> SimulatorStatusResponse:
        """Return operational telemetry status of the simulator."""
        total_active = sum(int(c) for c in self.headcounts.values())
        bottlenecks = list(self.blocked_corridors.keys())
        return SimulatorStatusResponse(
            running=self.is_running,
            current_scenario=self.scenario,
            tick_interval_sec=self.tick_interval_sec,
            total_ticks=self.total_ticks,
            total_pilgrims_active=total_active,
            last_tick_time=datetime.utcnow(),
            corridor_bottlenecks=bottlenecks,
        )

    async def _simulation_loop(self) -> None:
        """Periodic async loop advancing crowd state every 3 seconds."""
        while self.is_running:
            try:
                payloads = self.step()
                # Feed generated batch into the production TelemetryService
                await telemetry_service.ingest_batch(payloads)
                await asyncio.sleep(self.tick_interval_sec)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in simulation step: {e}", exc_info=True)
                await asyncio.sleep(self.tick_interval_sec)


# Global singleton instance (1.5s ticks for smooth real-time updates)
crowd_simulator = KumbhCrowdSimulator(tick_interval_sec=1.5)
