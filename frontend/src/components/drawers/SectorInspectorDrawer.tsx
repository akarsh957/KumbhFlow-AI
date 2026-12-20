"use client";

import React from "react";
import Link from "next/link";
import { X, ArrowRight, AlertCircle } from "lucide-react";
import { SectorData, riskLabel, riskStyles } from "@/lib/types";

interface SectorInspectorDrawerProps {
  sector: SectorData | null;
  onClose: () => void;
}

export function SectorInspectorDrawer({ sector, onClose }: SectorInspectorDrawerProps) {
  if (!sector) return null;
  const st = riskStyles(sector.risk);
  const thresholdLabel =
    sector.risk === "CRITICAL"
      ? "CRITICAL | >=4.0 p/m²"
      : sector.risk === "ELEVATED"
      ? "ELEVATED | 2.0–3.99 p/m²"
      : "SAFE | <2.0 p/m²";

  return (
    <div className="fixed inset-y-0 right-0 z-40 flex w-[380px] max-w-full flex-col border-l border-[#E2E8F0] bg-[#FFFFFF] shadow-sm">
      {/* Header */}
      <div className="flex items-start justify-between border-b border-[#E2E8F0] px-5 py-4">
        <div>
          <div className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]">
            Live Sector Map / Sector Inspector
          </div>
          <h2 className="mt-1 text-[18px] font-semibold text-[#0F172A]">{sector.name}</h2>
          <p className="text-[12px] text-[#64748B]">{sector.subLabel}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md p-1.5 text-[#64748B] transition-colors hover:bg-[#F1F5F9] hover:text-[#0F172A]"
          aria-label="Close sector inspector"
        >
          <X className="h-4 w-4" strokeWidth={1.5} />
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 space-y-5 overflow-y-auto p-5">
        {/* Large Bordered Density Card */}
        <div className={`rounded-lg border p-4 ${st.border} ${st.bg}`}>
          <div className="flex items-center justify-between">
            <span className={`text-[11px] font-semibold uppercase tracking-wider ${st.text}`}>
              Current Density
            </span>
            <span
              className={`rounded-full border bg-white/80 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${st.border} ${st.text}`}
            >
              {riskLabel(sector.risk)}
            </span>
          </div>
          <div className="tabular-mono mt-2 flex items-baseline gap-1.5">
            <span className={`text-[32px] font-semibold leading-none ${st.text}`}>
              {sector.densityPsm.toFixed(2)}
            </span>
            <span className={`text-[13px] font-medium ${st.text}`}>p/m²</span>
          </div>
          <div className={`tabular-mono mt-2 text-[11px] font-medium ${st.text}`}>
            {thresholdLabel}
          </div>
        </div>

        {/* Key Telemetry Metrics */}
        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
              Est. Headcount
            </div>
            <div className="tabular-mono mt-1 text-[16px] font-semibold text-[#0F172A]">
              {sector.headcount.toLocaleString()}
            </div>
          </div>
          <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
              Avg Velocity
            </div>
            <div className="tabular-mono mt-1 text-[16px] font-semibold text-[#0F172A]">
              {sector.velocityMps.toFixed(2)} m/s
            </div>
          </div>
          <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
              Inflow Rate
            </div>
            <div className="tabular-mono mt-1 text-[14px] font-semibold text-[#0F172A]">
              {sector.inflowPerMin.toLocaleString()} p/m
            </div>
          </div>
          <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
              Outflow Rate
            </div>
            <div className="tabular-mono mt-1 text-[14px] font-semibold text-[#0F172A]">
              {sector.outflowPerMin.toLocaleString()} p/m
            </div>
          </div>
        </div>

        {/* Operational Context Advisory Box */}
        <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#0F172A]">
            <AlertCircle className="h-3.5 w-3.5 text-[#2563EB]" strokeWidth={1.5} />
            <span>Operational context</span>
          </div>
          <p className="mt-2 text-[13px] leading-relaxed text-[#475569]">{sector.advisory}</p>
        </div>
      </div>

      {/* Footer Quick Navigation */}
      <div className="space-y-2 border-t border-[#E2E8F0] bg-[#F8FAFC] p-4">
        <Link
          href="/forecasting"
          className="flex w-full items-center justify-between rounded-md border border-[#2563EB] bg-[#2563EB] px-3.5 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#1D4ED8]"
        >
          <span>Open Surge Forecasting</span>
          <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
        </Link>
        <Link
          href="/incidents"
          className="flex w-full items-center justify-between rounded-md border border-[#E2E8F0] bg-[#FFFFFF] px-3.5 py-2 text-[13px] font-medium text-[#0F172A] transition-colors hover:bg-[#F1F5F9]"
        >
          <span>Open Incident Watchdog</span>
          <ArrowRight className="h-4 w-4 text-[#64748B]" strokeWidth={1.5} />
        </Link>
      </div>
    </div>
  );
}
