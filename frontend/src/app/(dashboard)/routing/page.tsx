"use client";

import React, { useState } from "react";
import { ArrowRight, Radio, Sparkles } from "lucide-react";
import { DEFAULT_ROUTES } from "@/lib/mockData";
import { RouteComparisonMap } from "@/components/map/RouteComparisonMap";
import { BroadcastModal } from "@/components/drawers/BroadcastModal";

const ORIGINS = ["Prayagraj Jn", "Parade Ground", "Kali Sadak Chowk", "Ram Ghat"];
const DESTINATIONS = ["Arail Ghat", "Sangam Nose Ghat", "Ram Ghat", "Medical Triage"];

export default function RoutingPage() {
  const [travelMode, setTravelMode] = useState<"PILGRIM" | "EMERGENCY">("PILGRIM");
  const [origin, setOrigin] = useState("Prayagraj Jn");
  const [destination, setDestination] = useState("Arail Ghat");
  const [selectedRouteId, setSelectedRouteId] = useState<"direct" | "ai">("ai");
  const [broadcastOpen, setBroadcastOpen] = useState(false);
  const [broadcastSent, setBroadcastSent] = useState(false);

  const routes = DEFAULT_ROUTES[travelMode];

  return (
    <div className="mx-auto max-w-[1440px] space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tabular-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
            Field Operations / 03 Routing
          </div>
          <h1 className="mt-1 text-[24px] font-semibold tracking-tight text-[#0F172A]">
            Dynamic Routing
          </h1>
          <p className="mt-0.5 text-[13px] text-[#64748B]">
            Compare routes and publish guidance to field signage.
          </p>
        </div>

        <span className="tabular-mono inline-flex items-center gap-2 rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#059669]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#059669]" />
          NetworkX Ready
        </span>
      </div>

      {/* Top Control Strip */}
      <div className="grid grid-cols-1 gap-4 rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4 lg:grid-cols-12 lg:items-center">
        <div className="flex flex-wrap items-end gap-4 lg:col-span-7">
          {/* Travel Mode Toggle */}
          <div>
            <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]">
              Travel Mode
            </div>
            <div className="inline-flex rounded-md border border-[#E2E8F0] bg-[#F1F5F9] p-0.5">
              {(["PILGRIM", "EMERGENCY"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => {
                    setTravelMode(m);
                    setSelectedRouteId("ai");
                  }}
                  className={`rounded px-3.5 py-1.5 text-[12px] font-medium transition-colors ${
                    travelMode === m
                      ? "bg-[#FFFFFF] text-[#0F172A] shadow-xs"
                      : "text-[#64748B] hover:text-[#0F172A]"
                  }`}
                >
                  {m === "PILGRIM" ? "Pilgrim" : "Emergency"}
                </button>
              ))}
            </div>
          </div>

          {/* Origin Dropdown */}
          <div className="min-w-[160px] flex-1">
            <label
              htmlFor="route-origin"
              className="mb-1.5 block text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]"
            >
              Origin
            </label>
            <select
              id="route-origin"
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              className="w-full rounded-md border border-[#E2E8F0] bg-[#FFFFFF] px-3 py-1.5 text-[13px] font-medium text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
            >
              {ORIGINS.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </div>

          {/* Destination Dropdown */}
          <div className="min-w-[160px] flex-1">
            <label
              htmlFor="route-dest"
              className="mb-1.5 block text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]"
            >
              Destination
            </label>
            <select
              id="route-dest"
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              className="w-full rounded-md border border-[#E2E8F0] bg-[#FFFFFF] px-3 py-1.5 text-[13px] font-medium text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
            >
              {DESTINATIONS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Right Blue Callout Card */}
        <div className="rounded-md border border-[#BFDBFE] bg-[#EFF6FF] p-3.5 lg:col-span-5">
          <div className="tabular-mono flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-[#1D4ED8]">
            <Sparkles className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>Recommendation / RTE-024</span>
          </div>
          <p className="mt-1 text-[13px] font-semibold text-[#0F172A]">
            Bypass the Yamuna crossing queue
          </p>
          <p className="mt-0.5 text-[12px] text-[#1E40AF]">
            Via Parade Ground and marked connectors (-55% peak density exposure)
          </p>
        </div>
      </div>

      {/* Middle Comparison Grid: 35% Left Route Cards / 65% Right Map */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="space-y-4 xl:col-span-4">
          {routes.map((rt) => {
            const isAI = rt.id === "ai";
            const isSelected = selectedRouteId === rt.id;
            return (
              <button
                key={rt.id}
                type="button"
                onClick={() => setSelectedRouteId(rt.id)}
                className={`w-full rounded-lg border bg-[#FFFFFF] p-5 text-left transition-colors ${
                  isSelected && isAI
                    ? "border-[#2563EB] ring-1 ring-[#BFDBFE]"
                    : isSelected
                    ? "border-[#94A3B8]"
                    : "border-[#E2E8F0] hover:border-[#CBD5E1]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[15px] font-semibold text-[#0F172A]">{rt.label}</span>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                      isAI
                        ? "border-[#BFDBFE] bg-[#EFF6FF] text-[#2563EB]"
                        : "border-[#FDE68A] bg-[#FFFBEB] text-[#D97706]"
                    }`}
                  >
                    {rt.badge}
                  </span>
                </div>

                <div className="tabular-mono mt-4 grid grid-cols-3 gap-2 border-y border-[#E2E8F0] py-3">
                  <div>
                    <div className="text-[10px] font-semibold uppercase text-[#64748B]">
                      Distance
                    </div>
                    <div className="mt-1 text-[16px] font-semibold text-[#0F172A]">
                      {rt.distanceKm.toFixed(1)} km
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-semibold uppercase text-[#64748B]">ETA</div>
                    <div className="mt-1 text-[16px] font-semibold text-[#0F172A]">
                      {rt.durationMin} min
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-semibold uppercase text-[#64748B]">
                      Peak Density
                    </div>
                    <div
                      className={`mt-1 text-[16px] font-semibold ${
                        rt.peakDensityPsm >= 4.0
                          ? "text-[#DC2626]"
                          : rt.peakDensityPsm >= 2.0
                          ? "text-[#D97706]"
                          : "text-[#059669]"
                      }`}
                    >
                      {rt.peakDensityPsm.toFixed(2)}
                    </div>
                  </div>
                </div>

                <div className="mt-3 text-[12px] text-[#475569]">{rt.summary}</div>
                <div className="mt-2 flex flex-wrap items-center gap-1 text-[11px] text-[#64748B]">
                  {rt.pathNodes.map((n, i) => (
                    <React.Fragment key={n}>
                      <span>{n}</span>
                      {i < rt.pathNodes.length - 1 && <span className="text-[#CBD5E1]">→</span>}
                    </React.Fragment>
                  ))}
                </div>
              </button>
            );
          })}
        </div>

        {/* Right: Route Preview Schematic Map */}
        <section className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5 xl:col-span-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[15px] font-semibold text-[#0F172A]">Route preview</h2>
              <p className="text-[12px] text-[#64748B]">
                {origin} → {destination} • {travelMode === "PILGRIM" ? "Pilgrim safe flow" : "Emergency clearance"}
              </p>
            </div>
          </div>
          <RouteComparisonMap
            routes={routes}
            selectedRouteId={selectedRouteId}
            originLabel={origin}
            destinationLabel={destination}
            onSelectRoute={setSelectedRouteId}
          />
        </section>
      </div>

      {/* Bottom Action Bar: Publish to Field Signage */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5">
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-[#BFDBFE] bg-[#EFF6FF] text-[#2563EB]">
            <Radio className="h-4 w-4" strokeWidth={1.5} />
          </div>
          <div>
            <h2 className="text-[14px] font-semibold text-[#0F172A]">
              Publish to field signage
            </h2>
            <p className="text-[12px] text-[#64748B]">
              Preview the message before sending to 6 connected boards.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setBroadcastSent(false);
            setBroadcastOpen(true);
          }}
          className="inline-flex items-center gap-2 rounded-md bg-[#2563EB] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#1D4ED8]"
        >
          <span>Review broadcast</span>
          <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
        </button>
      </section>

      <BroadcastModal
        open={broadcastOpen}
        origin={origin}
        destination={destination}
        sent={broadcastSent}
        onClose={() => setBroadcastOpen(false)}
        onConfirm={() => setBroadcastSent(true)}
      />
    </div>
  );
}
