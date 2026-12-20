import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, AsyncGenerator, Set
import redis.asyncio as aioredis
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.spatial import Zone, TelemetrySnapshot, RiskStatus, ZoneType
from app.schemas.telemetry import (
    ZoneTelemetryPayload,
    ZoneLiveState,
    LiveCorridorState,
    LiveKumbhTelemetrySnapshot,
    SimulationScenario,
)
from app.services.graph_service import graph_manager
from app.seed.seed_data import KUMBH_ZONES_SEED

logger = logging.getLogger("kumbhflow.telemetry")

REDIS_CHANNEL = "kumbh:telemetry:stream"
HISTORY_CAP = 30  # Keep last 30 ticks for ML time-series forecasting


class TelemetryService:
    """
    High-Throughput Redis State & Batch Persistence Service.
    Maintains sub-second hot crowd density state in Redis, updates the in-memory
    NetworkX graph weights in real time, publishes SSE updates to active clients,
    and flushes cold snapshots to PostgreSQL in bulk every 60 seconds.
    """

    def __init__(self) -> None:
        self.redis_client: Optional[aioredis.Redis] = None
        self.redis_available: bool = False
        
        # Local memory fallback if Redis is temporarily unreachable
        self._memory_zone_states: Dict[str, ZoneLiveState] = {}
        self._memory_zone_history: Dict[str, List[Dict[str, Any]]] = {}

        # Cache of static zone spatial attributes for O(1) density calculation
        self._zone_meta_cache: Dict[str, Dict[str, Any]] = {}
        self._init_zone_cache()

        # In-memory SSE client subscriber queues
        self._sse_subscribers: Set[asyncio.Queue] = set()

        # Active simulation scenario
        self.active_scenario: SimulationScenario = SimulationScenario.NORMAL_FLOW

        # Background flush task handle
        self._flush_task: Optional[asyncio.Task] = None
        self._is_running: bool = False

    def _init_zone_cache(self) -> None:
        """Seed metadata cache from pre-defined Kumbh sectors."""
        for z in KUMBH_ZONES_SEED:
            self._zone_meta_cache[z["id"]] = {
                "name": z["name"],
                "zone_type": z["zone_type"],
                "area_sq_meters": z["area_sq_meters"],
                "safe_capacity": z["safe_capacity"],
                "critical_capacity": z["critical_capacity"],
            }

    async def connect_redis(self) -> bool:
        """Initialize async Redis client with Upstash TLS compatibility and health check."""
        try:
            url = settings.REDIS_URL.strip()
            kwargs: Dict[str, Any] = {
                "decode_responses": True,
                "socket_timeout": 2.0,
                "socket_connect_timeout": 2.0,
                "retry_on_timeout": True,
                "health_check_interval": 30,
            }
            if url.startswith("rediss://"):
                kwargs["ssl_cert_reqs"] = "none"

            self.redis_client = aioredis.from_url(url, **kwargs)
            await self.redis_client.ping()
            self.redis_available = True
            logger.info("Connected to Redis for sub-second telemetry caching.")
            return True
        except Exception as e:
            self.redis_available = False
            self.redis_client = None
            logger.info(f"Redis offline: operating in high-performance in-memory state fallback mode ({e}).")
            return False

    async def close_redis(self) -> None:
        """Gracefully close Redis connections and background flush task."""
        self._is_running = False
        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
        self._flush_task = None
        if self.redis_client:
            try:
                await self.redis_client.aclose()
            except Exception:
                pass
            self.redis_client = None
            logger.info("Closed Redis connections.")

    async def warm_up_zone_metadata(self) -> None:
        """
        Refresh zone metadata cache from PostgreSQL if available,
        otherwise keep seeded defaults.
        """
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(Zone)
                res = await session.execute(stmt)
                zones = list(res.scalars().all())
                for z in zones:
                    self._zone_meta_cache[z.id] = {
                        "name": z.name,
                        "zone_type": z.zone_type,
                        "area_sq_meters": z.area_sq_meters,
                        "safe_capacity": z.safe_capacity,
                        "critical_capacity": z.critical_capacity,
                    }
                logger.info(f"Loaded {len(zones)} zone profiles into TelemetryService cache.")
        except Exception as err:
            logger.info(f"Using default static zone cache ({len(self._zone_meta_cache)} zones): {err}")

    # -------------------------------------------------------------------------
    # Ingestion Pipeline
    # -------------------------------------------------------------------------

    async def ingest_batch(
        self,
        payloads: List[ZoneTelemetryPayload],
    ) -> List[ZoneLiveState]:
        """
        Atomically ingests a batch of telemetry packets:
          1. Computes live crowd metrics (density, risk, time-to-critical).
          2. Updates Redis hash `zone:{id}:state` and pushes to capped history `zone:{id}:history`.
          3. Recalculates NetworkX graph routing weights instantaneously.
          4. Publishes to Redis pub/sub and dispatches to active SSE streams.
        """
        computed_states: List[ZoneLiveState] = []
        redis_pipeline = self.redis_client.pipeline() if (self.redis_available and self.redis_client) else None

        for payload in payloads:
            meta = self._zone_meta_cache.get(payload.zone_id)
            if not meta:
                meta = {
                    "name": payload.zone_id,
                    "zone_type": ZoneType.HOLDING_AREA,
                    "area_sq_meters": 10000.0,
                    "safe_capacity": 20000,
                    "critical_capacity": 40000,
                }

            live_state = ZoneLiveState.compute_from_raw(
                payload=payload,
                name=meta["name"],
                zone_type=meta["zone_type"],
                area_sq_meters=meta["area_sq_meters"],
                safe_capacity=meta["safe_capacity"],
                critical_capacity=meta["critical_capacity"],
            )
            computed_states.append(live_state)

            # 1. Update in-memory fallback
            self._memory_zone_states[live_state.zone_id] = live_state
            if live_state.zone_id not in self._memory_zone_history:
                self._memory_zone_history[live_state.zone_id] = []
            history_item = {
                "timestamp": live_state.last_updated.isoformat(),
                "headcount": live_state.headcount,
                "density_psm": live_state.density_psm,
                "risk_status": live_state.risk_status.value,
            }
            self._memory_zone_history[live_state.zone_id].insert(0, history_item)
            if len(self._memory_zone_history[live_state.zone_id]) > HISTORY_CAP:
                self._memory_zone_history[live_state.zone_id].pop()

            # 2. Redis Pipeline Batching
            if redis_pipeline:
                state_key = f"zone:{live_state.zone_id}:state"
                hist_key = f"zone:{live_state.zone_id}:history"
                state_json = live_state.model_dump_json()

                redis_pipeline.set(state_key, state_json)
                redis_pipeline.lpush(hist_key, json.dumps(history_item))
                redis_pipeline.ltrim(hist_key, 0, HISTORY_CAP - 1)

            # 3. Synchronize NetworkX graph weights instantaneously
            graph_manager.update_node_and_edge_weights(
                zone_id=live_state.zone_id,
                headcount=live_state.headcount,
                density_psm=live_state.density_psm,
                risk_status=live_state.risk_status,
            )

        # Execute Redis pipeline atomically with circuit-breaker on disconnect
        if redis_pipeline:
            try:
                # Also publish to Pub/Sub
                stream_payload = json.dumps({
                    "type": "telemetry_batch",
                    "timestamp": datetime.utcnow().isoformat(),
                    "scenario": self.active_scenario.value,
                    "zones": [s.model_dump(mode="json") for s in computed_states],
                })
                redis_pipeline.publish(REDIS_CHANNEL, stream_payload)
                await redis_pipeline.execute()
            except Exception as red_err:
                logger.warning(f"Redis pipeline execution error (falling back to memory): {red_err}")
                self.redis_available = False

        # 4. Broadcast to local SSE queues
        await self._broadcast_to_sse(computed_states)

        return computed_states

    async def _broadcast_to_sse(self, states: List[ZoneLiveState]) -> None:
        """Dispatches telemetry tick event to all open SSE connections."""
        if not self._sse_subscribers:
            return

        event_data = {
            "type": "telemetry_tick",
            "timestamp": datetime.utcnow().isoformat(),
            "active_scenario": self.active_scenario.value,
            "zones": [s.model_dump(mode="json") for s in states],
            "corridors": graph_manager.get_all_edge_weights(),
        }
        dead_queues = set()
        for q in self._sse_subscribers:
            try:
                q.put_nowait(event_data)
            except asyncio.QueueFull:
                dead_queues.add(q)
            except Exception:
                dead_queues.add(q)

        self._sse_subscribers.difference_update(dead_queues)

    # -------------------------------------------------------------------------
    # Server-Sent Events (SSE) Subscription
    # -------------------------------------------------------------------------

    async def subscribe_sse(self, request: Optional[Any] = None) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Yields real-time Server-Sent Events to connected frontend clients.
        Checks client disconnect status and cleans up subscriber queues reliably.
        """
        queue: asyncio.Queue = asyncio.Queue(maxsize=50)
        self._sse_subscribers.add(queue)

        # Emit initial state snapshot immediately upon connection
        initial_snapshot = await self.get_system_snapshot()
        yield {
            "event": "initial_state",
            "data": json.dumps(initial_snapshot.model_dump(mode="json")),
        }

        try:
            while True:
                if request is not None:
                    try:
                        if await request.is_disconnected():
                            break
                    except Exception:
                        break
                try:
                    event_data = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield {
                        "event": "tick",
                        "data": json.dumps(event_data),
                    }
                except asyncio.TimeoutError:
                    # Emit keep-alive comment ping so proxies/browsers keep SSE open
                    yield {"comment": "keep-alive"}
        except asyncio.CancelledError:
            pass
        finally:
            self._sse_subscribers.discard(queue)

    # -------------------------------------------------------------------------
    # Query API (Sub-15ms Responses)
    # -------------------------------------------------------------------------

    async def get_live_states(self) -> Dict[str, ZoneLiveState]:
        """Fetch latest state for all zones from Redis or in-memory fallback."""
        if self.redis_available and self.redis_client:
            try:
                keys = [f"zone:{zid}:state" for zid in self._zone_meta_cache.keys()]
                if keys:
                    values = await self.redis_client.mget(keys)
                    res = {}
                    for v in values:
                        if v:
                            item = ZoneLiveState.model_validate_json(v)
                            res[item.zone_id] = item
                    if res:
                        return res
            except Exception as e:
                logger.warning(f"Failed to fetch live states from Redis: {e}")

        # Fallback to local in-memory states or generate baseline from metadata
        if not self._memory_zone_states:
            for zid, meta in self._zone_meta_cache.items():
                baseline_count = int(meta["area_sq_meters"] * 0.85)
                self._memory_zone_states[zid] = ZoneLiveState(
                    zone_id=zid,
                    name=meta["name"],
                    zone_type=meta["zone_type"],
                    area_sq_meters=meta["area_sq_meters"],
                    safe_capacity=meta["safe_capacity"],
                    critical_capacity=meta["critical_capacity"],
                    headcount=baseline_count,
                    density_psm=0.85,
                    capacity_utilization_pct=42.5,
                    inflow_per_min=500,
                    outflow_per_min=500,
                    net_flow_rate=0,
                    avg_walking_speed_mps=1.1,
                    risk_status=RiskStatus.GREEN,
                    time_to_critical_mins=None,
                    last_updated=datetime.utcnow(),
                )

        return dict(self._memory_zone_states)

    async def get_zone_history(self, zone_id: str) -> List[Dict[str, Any]]:
        """Retrieve recent time-series sliding window for a specific zone."""
        if self.redis_available and self.redis_client:
            try:
                raw_items = await self.redis_client.lrange(f"zone:{zone_id}:history", 0, HISTORY_CAP - 1)
                if raw_items:
                    return [json.loads(item) for item in raw_items]
            except Exception as e:
                logger.warning(f"Failed to fetch history from Redis for {zone_id}: {e}")

        return list(self._memory_zone_history.get(zone_id, []))

    async def get_system_snapshot(self) -> LiveKumbhTelemetrySnapshot:
        """Returns consolidated snapshot of all zones, corridors, and system risk."""
        zone_states = await self.get_live_states()
        total_pilgrims = sum(z.headcount for z in zone_states.values())

        # Determine overall risk
        overall_risk = RiskStatus.GREEN
        for z in zone_states.values():
            if z.risk_status == RiskStatus.RED:
                overall_risk = RiskStatus.RED
                break
            elif z.risk_status == RiskStatus.AMBER:
                overall_risk = RiskStatus.AMBER

        corridors = []
        for edge in graph_manager.get_all_edge_weights():
            max_flow = int(edge.get("max_flow_per_min", 1000) or 1000)
            mult = float(edge.get("bottleneck_multiplier", 1.0) or 1.0)
            effective_flow = int(max(0.0, max_flow / max(1.0, mult)))
            corridors.append(
                LiveCorridorState(
                    corridor_id=edge.get("corridor_id") or "CORR_UNKNOWN",
                    name=edge.get("corridor_id") or "Pathway",
                    source_zone_id=edge.get("source", ""),
                    target_zone_id=edge.get("target", ""),
                    length_meters=float(edge.get("length_meters", 100.0) or 100.0),
                    width_meters=float(edge.get("width_meters", 12.0) or 12.0),
                    max_flow_per_min=max_flow,
                    current_flow_per_min=effective_flow,
                    current_weight=float(edge.get("current_weight", 100.0) or 100.0),
                    is_emergency=bool(edge.get("is_emergency", False)),
                    is_blocked=bool(edge.get("is_blocked", False) or mult >= 5.0),
                )
            )

        return LiveKumbhTelemetrySnapshot(
            timestamp=datetime.utcnow(),
            active_scenario=self.active_scenario,
            total_pilgrims=total_pilgrims,
            overall_risk=overall_risk,
            zones=zone_states,
            corridors=corridors,
        )

    # -------------------------------------------------------------------------
    # Cold Storage Background Flush (Every 60 Seconds)
    # -------------------------------------------------------------------------

    async def start_background_flush(self, interval_seconds: int = 60) -> None:
        """Starts the periodic background PostgreSQL flush loop (idempotent)."""
        if self._is_running and self._flush_task and not self._flush_task.done():
            return
        self._is_running = True
        self._flush_task = asyncio.create_task(self._periodic_flush_worker(interval_seconds))
        logger.info(f"Periodic PostgreSQL cold storage flush worker started (interval={interval_seconds}s).")

    async def _periodic_flush_worker(self, interval_seconds: int) -> None:
        """Loop worker running every 60 seconds."""
        while self._is_running:
            try:
                await asyncio.sleep(interval_seconds)
                await self.flush_snapshots_to_postgres()
            except asyncio.CancelledError:
                break
            except Exception as err:
                logger.debug(f"Cold storage flush worker tick skipped: {err}")

    async def flush_snapshots_to_postgres(self) -> int:
        """
        Reads current states of all zones from Redis/memory and performs
        a single bulk INSERT into PostgreSQL `telemetry_snapshots` with safe rollback.
        """
        live_states = await self.get_live_states()
        if not live_states:
            return 0

        now = datetime.utcnow()
        records_to_insert = [
            TelemetrySnapshot(
                zone_id=state.zone_id,
                headcount=state.headcount,
                density_psm=state.density_psm,
                inflow_rate=state.inflow_per_min,
                outflow_rate=state.outflow_per_min,
                risk_status=state.risk_status,
                recorded_at=now,
            )
            for state in live_states.values()
        ]

        try:
            async with AsyncSessionLocal() as session:
                try:
                    session.add_all(records_to_insert)
                    await session.commit()
                    logger.info(f"Bulk-flushed {len(records_to_insert)} telemetry snapshots to PostgreSQL.")
                    return len(records_to_insert)
                except Exception:
                    await session.rollback()
                    raise
        except Exception as e:
            logger.debug(f"PostgreSQL snapshot insert skipped (database offline): {e}")
            return 0


# Global singleton instance
telemetry_service = TelemetryService()
