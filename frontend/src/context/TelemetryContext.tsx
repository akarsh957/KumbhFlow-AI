"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  ConnectionMode,
  CorridorRow,
  IncidentItem,
  ScenarioId,
  SectorData,
  SystemHealth,
  densityToRisk,
} from "@/lib/types";
import {
  INITIAL_CORRIDORS,
  INITIAL_INCIDENTS,
  INITIAL_SECTORS,
  applyScenarioToSectors,
} from "@/lib/mockData";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface TelemetryContextValue {
  sectors: SectorData[];
  corridors: CorridorRow[];
  incidents: IncidentItem[];
  scenario: ScenarioId;
  connectionMode: ConnectionMode;
  systemHealth: SystemHealth;
  selectedSectorId: string | null;
  setSelectedSectorId: (id: string | null) => void;
  totalFootfall: number;
  peakSector: SectorData;
  sectorCounts: { total: number; safe: number; elevated: number; critical: number };
  openIncidentCount: number;
  criticalIncidentCount: number;
  elevatedIncidentCount: number;
  acknowledgedIncidentCount: number;
  triggerScenario: (scenario: ScenarioId) => Promise<void>;
  toggleSopStep: (incidentId: string, stepNumber: string) => void;
  acknowledgeIncident: (incidentId: string) => void;
}

const TelemetryContext = createContext<TelemetryContextValue | null>(null);

export function TelemetryProvider({ children }: { children: React.ReactNode }) {
  const [sectors, setSectors] = useState<SectorData[]>(INITIAL_SECTORS);
  const [corridors, setCorridors] = useState<CorridorRow[]>(INITIAL_CORRIDORS);
  const [incidents, setIncidents] = useState<IncidentItem[]>(INITIAL_INCIDENTS);
  const [scenario, setScenario] = useState<ScenarioId>("NORMAL_FLOW");
  const [connectionMode, setConnectionMode] = useState<ConnectionMode>("RECONNECTING");
  const [selectedSectorId, setSelectedSectorId] = useState<string | null>(null);
  const [systemHealth, setSystemHealth] = useState<SystemHealth>({
    sseStream: "Reconnecting",
    postgis: "Healthy",
    networkx: "Ready",
  });

  // Sync live telemetry from FastAPI SSE stream with resilient sandbox fallback
  useEffect(() => {
    let es: EventSource | null = null;
    let disposed = false;

    const applyLiveZones = (rawZones: unknown) => {
      if (disposed || !rawZones) return;
      const list = Array.isArray(rawZones)
        ? rawZones
        : typeof rawZones === "object"
        ? Object.values(rawZones as Record<string, Record<string, unknown>>)
        : [];
      if (list.length === 0) return;

      setSectors((prev) =>
        prev.map((sec) => {
          const match = list.find(
            (z) => (z as Record<string, unknown>).zone_id === sec.id
          ) as Record<string, unknown> | undefined;
          if (!match) return sec;
          const density = Number(match.density_psm ?? sec.densityPsm);
          const velocity = Number(match.avg_walking_speed_mps ?? sec.velocityMps);
          const headcount = Number(match.headcount ?? sec.headcount);
          return {
            ...sec,
            densityPsm: Number(density.toFixed(2)),
            velocityMps: Number(velocity.toFixed(2)),
            headcount: Math.round(headcount),
            inflowPerMin: Number(match.inflow_per_min ?? sec.inflowPerMin),
            outflowPerMin: Number(match.outflow_per_min ?? sec.outflowPerMin),
            risk: densityToRisk(density),
          };
        })
      );
    };

    try {
      es = new EventSource(`${API_BASE}/api/v1/telemetry/stream`);

      const handleOpen = () => {
        if (disposed) return;
        setConnectionMode("LIVE");
        setSystemHealth({ sseStream: "Connected", postgis: "Healthy", networkx: "Ready" });
      };

      const handleEvent = (event: MessageEvent) => {
        if (disposed) return;
        try {
          const payload = JSON.parse(event.data);
          handleOpen();
          applyLiveZones(payload.zones);
          if (payload.active_scenario) {
            setScenario(payload.active_scenario as ScenarioId);
          }
        } catch {
          // Ignore malformed packet
        }
      };

      const handleError = () => {
        if (disposed) return;
        setConnectionMode("SANDBOX");
        setSystemHealth({ sseStream: "Offline", postgis: "Standby", networkx: "Ready" });
      };

      es.onopen = handleOpen;
      es.onerror = handleError;
      es.addEventListener("initial_state", handleEvent);
      es.addEventListener("tick", handleEvent);
      es.onmessage = handleEvent;
    } catch {
      setConnectionMode("SANDBOX");
      setSystemHealth({ sseStream: "Offline", postgis: "Standby", networkx: "Ready" });
    }

    return () => {
      disposed = true;
      if (es) es.close();
    };
  }, []);

  // Keep corridor table synced with current sector metrics
  useEffect(() => {
    setCorridors((prev) =>
      prev.map((row) => {
        const sec = sectors.find((s) => s.id === row.sectorId);
        if (!sec) return row;
        const forecast = Number(
          Math.min(
            5.6,
            sec.densityPsm + (sec.densityPsm >= 3.5 ? 0.24 : sec.densityPsm >= 2.0 ? 0.18 : 0.12)
          ).toFixed(2)
        );
        return {
          ...row,
          velocityMps: sec.velocityMps,
          nowPsm: sec.densityPsm,
          forecast15mPsm: forecast,
          bottleneck: densityToRisk(forecast),
        };
      })
    );
  }, [sectors]);

  const triggerScenario = useCallback(async (nextScenario: ScenarioId) => {
    setScenario(nextScenario);
    // Apply immediately to local UI state so Evaluator Sandbox always feels instantaneous
    setSectors((prev) => applyScenarioToSectors(prev, nextScenario));

    // Also attempt syncing with FastAPI backend if reachable
    try {
      const body =
        nextScenario === "PLUS_5K_SURGE"
          ? { action: "inject_surge", surge_zone_id: "GHAT_SANGAM_NOSE", surge_count: 5000 }
          : { action: "set_scenario", scenario: nextScenario };

      const res = await fetch(`${API_BASE}/api/v1/telemetry/simulator/control`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.ok) {
        setConnectionMode("LIVE");
        setSystemHealth({ sseStream: "Connected", postgis: "Healthy", networkx: "Ready" });
      }
    } catch {
      // Fallback already applied locally
      setConnectionMode("SANDBOX");
    }
  }, []);

  const toggleSopStep = useCallback((incidentId: string, stepNumber: string) => {
    setIncidents((prev) =>
      prev.map((inc) => {
        if (inc.id !== incidentId) return inc;
        return {
          ...inc,
          sopSteps: inc.sopSteps.map((st) =>
            st.number === stepNumber ? { ...st, completed: !st.completed } : st
          ),
        };
      })
    );
  }, []);

  const acknowledgeIncident = useCallback((incidentId: string) => {
    const stamp = new Date().toLocaleTimeString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour12: false,
    });
    setIncidents((prev) =>
      prev.map((inc) =>
        inc.id === incidentId
          ? { ...inc, acknowledged: true, acknowledgedAt: `${stamp} IST` }
          : inc
      )
    );
  }, []);

  const derived = useMemo(() => {
    const sorted = [...sectors].sort((a, b) => b.densityPsm - a.densityPsm);
    const peakSector = sorted[0] ?? INITIAL_SECTORS[0];
    const totalFootfall = sectors.reduce((acc, s) => acc + s.headcount, 0);
    const critical = sectors.filter((s) => s.risk === "CRITICAL").length;
    const elevated = sectors.filter((s) => s.risk === "ELEVATED").length;
    const safe = Math.max(0, 24 - critical - elevated);

    const openIncidentCount = incidents.filter((i) => !i.acknowledged).length;
    const criticalIncidentCount = incidents.filter((i) => i.severity === "CRITICAL").length;
    const elevatedIncidentCount = incidents.filter((i) => i.severity === "ELEVATED").length;
    const acknowledgedIncidentCount = incidents.filter((i) => i.acknowledged).length;

    return {
      peakSector,
      totalFootfall,
      sectorCounts: { total: 24, safe, elevated, critical },
      openIncidentCount,
      criticalIncidentCount,
      elevatedIncidentCount,
      acknowledgedIncidentCount,
    };
  }, [sectors, incidents]);

  const value: TelemetryContextValue = {
    sectors,
    corridors,
    incidents,
    scenario,
    connectionMode,
    systemHealth,
    selectedSectorId,
    setSelectedSectorId,
    ...derived,
    triggerScenario,
    toggleSopStep,
    acknowledgeIncident,
  };

  return <TelemetryContext.Provider value={value}>{children}</TelemetryContext.Provider>;
}

export function useTelemetry(): TelemetryContextValue {
  const ctx = useContext(TelemetryContext);
  if (!ctx) throw new Error("useTelemetry must be used within TelemetryProvider");
  return ctx;
}
