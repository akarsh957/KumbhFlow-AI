"use client";

import React, { useMemo, useState } from "react";
import { Layers, ArrowUpRight, AlertTriangle } from "lucide-react";
import { useTelemetry } from "@/context/TelemetryContext";
import { SangamSchematicMap } from "@/components/map/SangamSchematicMap";
import { SectorInspectorDrawer } from "@/components/drawers/SectorInspectorDrawer";
import { riskLabel, riskStyles } from "@/lib/types";

export default function OverviewPage() {
  const {
    sectors,
    selectedSectorId,
    setSelectedSectorId,
    totalFootfall,
    peakSector,
    sectorCounts,
    connectionMode,
  } = useTelemetry();

  const [showDensityLayer, setShowDensityLayer] = useState(true);

  const watchlist = useMemo(
    () => [...sectors].sort((a, b) => b.densityPsm - a.densityPsm).slice(0, 6),
    [sectors]
  );

  const selectedSector = useMemo(
    () => sectors.find((s) => s.id === selectedSectorId) ?? null,
    [sectors, selectedSectorId]
  );

  const peakSt = riskStyles(peakSector.risk);

  return (
    <div className="mx-auto max-w-[1440px] space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tabular-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
            Field Operations / 01 Overview
          </div>
          <h1 className="mt-1 text-[24px] font-semibold tracking-tight text-[#0F172A]">
            Live Sector Map
          </h1>
          <p className="mt-0.5 text-[13px] text-[#64748B]">
            Track sector density, corridor conditions, and priority safety signals.
          </p>
        </div>

        <span
          className={`tabular-mono inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[11px] font-semibold uppercase tracking-wider ${
            connectionMode === "LIVE"
              ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#059669]"
              : "border-[#FDE68A] bg-[#FFFBEB] text-[#D97706]"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              connectionMode === "LIVE" ? "bg-[#059669]" : "bg-[#D97706]"
            }`}
          />
          {connectionMode === "LIVE" ? "Live Telemetry" : "Sandbox / Degraded"}
        </span>
      </div>

      {/* Offline Banner if Degraded */}
      {connectionMode === "SANDBOX" && (
        <div className="flex items-center gap-2.5 rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-4 py-2.5 text-[12px] text-[#92400E]">
          <AlertTriangle className="h-4 w-4 shrink-0 text-[#D97706]" strokeWidth={1.5} />
          <span>
            FastAPI telemetry stream unreachable — displaying interactive local sandbox state.
            All Evaluator Sandbox scenarios remain active.
          </span>
        </div>
      )}

      {/* 4-Column KPI Summary Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Est. Footfall
          </div>
          <div className="tabular-mono mt-2 text-[26px] font-semibold leading-none text-[#0F172A]">
            {totalFootfall.toLocaleString()}
          </div>
          <div className="mt-2 inline-flex items-center gap-1 text-[12px] font-medium text-[#059669]">
            <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.75} />
            <span>3.4% vs. last 15 min</span>
          </div>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Peak Density
          </div>
          <div className={`tabular-mono mt-2 text-[26px] font-semibold leading-none ${peakSt.text}`}>
            {peakSector.densityPsm.toFixed(2)}
          </div>
          <div className={`mt-2 truncate text-[12px] font-medium ${peakSt.text}`}>
            p/m² • {peakSector.name}
          </div>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Sectors Monitored
          </div>
          <div className="tabular-mono mt-2 text-[26px] font-semibold leading-none text-[#0F172A]">
            {sectorCounts.total}
          </div>
          <div className="mt-2 text-[12px] text-[#64748B]">
            {sectorCounts.safe} safe / {sectorCounts.elevated} elevated / {sectorCounts.critical}{" "}
            critical
          </div>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Emergency Access
          </div>
          <div className="tabular-mono mt-2 text-[26px] font-semibold leading-none text-[#0F172A]">
            03
          </div>
          <div className="mt-2 text-[12px] font-medium text-[#2563EB]">
            Default lanes clear
          </div>
        </div>
      </div>

      {/* Main Split Grid: 68% Map / 32% Watchlist */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        {/* Left: Prayagraj Sector Grid Map Card */}
        <section className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5 xl:col-span-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-[15px] font-semibold text-[#0F172A]">
                Prayagraj sector grid
              </h2>
              <p className="text-[12px] text-[#64748B]">
                Ganga–Yamuna confluence • Operational schematic
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowDensityLayer((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-[12px] font-medium transition-colors ${
                showDensityLayer
                  ? "border-[#BFDBFE] bg-[#EFF6FF] text-[#1D4ED8]"
                  : "border-[#E2E8F0] bg-[#FFFFFF] text-[#475569] hover:bg-[#F8FAFC]"
              }`}
            >
              <Layers className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Density layer</span>
            </button>
          </div>

          <SangamSchematicMap
            sectors={sectors}
            selectedSectorId={selectedSectorId}
            showDensityLayer={showDensityLayer}
            onSelectSector={(id) => setSelectedSectorId(id)}
          />
        </section>

        {/* Right: Priority Watchlist Card */}
        <section className="flex flex-col rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5 xl:col-span-4">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-[15px] font-semibold text-[#0F172A]">Priority watchlist</h2>
              <p className="text-[12px] text-[#64748B]">Ranked by live sector density</p>
            </div>
          </div>

          <div className="flex-1 divide-y divide-[#E2E8F0] overflow-hidden rounded-md border border-[#E2E8F0]">
            {watchlist.map((sec, idx) => {
              const st = riskStyles(sec.risk);
              const isSelected = selectedSectorId === sec.id;
              return (
                <button
                  key={sec.id}
                  type="button"
                  onClick={() => setSelectedSectorId(sec.id)}
                  className={`flex w-full items-center justify-between gap-3 px-3.5 py-3 text-left transition-colors ${
                    isSelected ? "bg-[#F1F5F9]" : "bg-[#FFFFFF] hover:bg-[#F8FAFC]"
                  }`}
                >
                  <div className="flex min-w-0 items-start gap-2.5">
                    <span className="tabular-mono mt-0.5 text-[11px] font-semibold text-[#94A3B8]">
                      #{idx + 1}
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-[13px] font-semibold text-[#0F172A]">
                        {sec.name}
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-[#64748B]">
                        <span className="truncate">{sec.subLabel}</span>
                        <span
                          className={`inline-flex items-center rounded-full border px-2 py-0.2 text-[10px] font-semibold ${st.border} ${st.bg} ${st.text}`}
                        >
                          {riskLabel(sec.risk)}
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className={`tabular-mono shrink-0 text-[13px] font-semibold ${st.text}`}>
                    {sec.densityPsm.toFixed(2)}{" "}
                    <span className="text-[10px] font-normal text-[#64748B]">p/m²</span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="mt-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-[11px] text-[#64748B]">
            <span className="font-semibold uppercase tracking-wider text-[#475569]">
              Select a sector to inspect
            </span>{" "}
            — Details open without covering the map.
          </div>
        </section>
      </div>

      {/* Slide-Over Sector Inspector Drawer */}
      <SectorInspectorDrawer
        sector={selectedSector}
        onClose={() => setSelectedSectorId(null)}
      />
    </div>
  );
}
