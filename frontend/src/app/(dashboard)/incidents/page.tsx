"use client";

import React, { useMemo, useState } from "react";
import { ArrowRight, Check, CheckCircle2 } from "lucide-react";
import { useTelemetry } from "@/context/TelemetryContext";
import { riskStyles } from "@/lib/types";

export default function IncidentsPage() {
  const {
    incidents,
    openIncidentCount,
    criticalIncidentCount,
    elevatedIncidentCount,
    acknowledgedIncidentCount,
    toggleSopStep,
    acknowledgeIncident,
  } = useTelemetry();

  const [selectedId, setSelectedId] = useState<string>(incidents[0]?.id ?? "inc-041");

  const selectedIncident = useMemo(
    () => incidents.find((i) => i.id === selectedId) ?? incidents[0],
    [incidents, selectedId]
  );

  return (
    <div className="mx-auto max-w-[1440px] space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tabular-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
            Field Operations / 04 Incidents
          </div>
          <h1 className="mt-1 text-[24px] font-semibold tracking-tight text-[#0F172A]">
            Incident Watchdog
          </h1>
          <p className="mt-0.5 text-[13px] text-[#64748B]">
            Triage crowd safety alerts and coordinate field response.
          </p>
        </div>

        <span
          className={`tabular-mono inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[11px] font-semibold uppercase tracking-wider ${
            openIncidentCount > 0
              ? "border-[#FECACA] bg-[#FEF2F2] text-[#DC2626]"
              : "border-[#A7F3D0] bg-[#ECFDF5] text-[#059669]"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              openIncidentCount > 0 ? "bg-[#DC2626]" : "bg-[#059669]"
            }`}
          />
          {openIncidentCount} Open Alerts
        </span>
      </div>

      {/* 3-Column Summary Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Critical
          </div>
          <div className="tabular-mono mt-2 text-[28px] font-semibold leading-none text-[#DC2626]">
            {String(criticalIncidentCount).padStart(2, "0")}
          </div>
          <div className="mt-2 text-[12px] text-[#64748B]">Needs immediate response</div>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Elevated
          </div>
          <div className="tabular-mono mt-2 text-[28px] font-semibold leading-none text-[#D97706]">
            {String(elevatedIncidentCount).padStart(2, "0")}
          </div>
          <div className="mt-2 text-[12px] text-[#64748B]">
            Monitor and verify with field teams
          </div>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
            Acknowledged
          </div>
          <div className="tabular-mono mt-2 text-[28px] font-semibold leading-none text-[#0F172A]">
            {String(acknowledgedIncidentCount).padStart(2, "0")}
          </div>
          <div className="mt-2 text-[12px] text-[#64748B]">
            {acknowledgedIncidentCount > 0
              ? "Dispatch confirmation recorded"
              : "Awaiting dispatch confirmation"}
          </div>
        </div>
      </div>

      {/* Two-Column Triage Workspace: 38% Alert Queue / 62% SOP Checklist */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        {/* Left: Alert Queue */}
        <section className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5 xl:col-span-5">
          <div className="mb-4">
            <h2 className="text-[15px] font-semibold text-[#0F172A]">Alert queue</h2>
            <p className="text-[12px] text-[#64748B]">
              {openIncidentCount} open • Highest severity first
            </p>
          </div>

          <div className="space-y-3">
            {incidents.map((inc) => {
              const st = riskStyles(inc.severity);
              const isSelected = selectedIncident?.id === inc.id;
              return (
                <button
                  key={inc.id}
                  type="button"
                  onClick={() => setSelectedId(inc.id)}
                  className={`w-full rounded-lg border p-4 text-left transition-colors ${
                    isSelected
                      ? "border-[#2563EB] bg-[#F8FAFC] ring-1 ring-[#BFDBFE]"
                      : "border-[#E2E8F0] bg-[#FFFFFF] hover:bg-[#F8FAFC]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="tabular-mono text-[11px] font-semibold text-[#64748B]">
                      {inc.code} • {inc.sectorName}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${st.border} ${st.bg} ${st.text}`}
                    >
                      {inc.severity}
                    </span>
                  </div>
                  <div className="mt-2 text-[14px] font-semibold text-[#0F172A]">
                    {inc.title}
                  </div>
                  <div className="mt-1 text-[12px] text-[#64748B]">{inc.metricDetail}</div>
                  <div className="mt-3 flex items-center justify-between text-[11px]">
                    <span className="tabular-mono text-[#64748B]">{inc.triggeredAt}</span>
                    {inc.acknowledged ? (
                      <span className="inline-flex items-center gap-1 font-medium text-[#059669]">
                        <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.75} />
                        Acknowledged {inc.acknowledgedAt}
                      </span>
                    ) : (
                      <span className="font-medium text-[#2563EB]">Review SOP →</span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* Right: Gate-Control SOP Checklist */}
        {selectedIncident && (
          <section className="flex flex-col rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5 xl:col-span-7">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E2E8F0] pb-4">
              <div>
                <div className="tabular-mono text-[11px] font-semibold uppercase tracking-[0.12em] text-[#64748B]">
                  {selectedIncident.code} / {selectedIncident.sectorName} / Operator Review
                </div>
                <h2 className="mt-1 text-[17px] font-semibold text-[#0F172A]">
                  Gate-control SOP
                </h2>
              </div>
              <div className="flex flex-col items-end gap-1.5">
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                    selectedIncident.acknowledged
                      ? "border-[#A7F3D0] bg-[#ECFDF5] text-[#059669]"
                      : "border-[#BFDBFE] bg-[#EFF6FF] text-[#2563EB]"
                  }`}
                >
                  {selectedIncident.acknowledged ? "Acknowledged" : "Response in progress"}
                </span>
                <span className="tabular-mono text-[10px] font-semibold text-[#64748B]">
                  {selectedIncident.triggerRule}
                </span>
              </div>
            </div>

            <div className="my-5 space-y-3">
              {selectedIncident.sopSteps.map((step) => (
                <button
                  key={step.number}
                  type="button"
                  onClick={() => toggleSopStep(selectedIncident.id, step.number)}
                  className={`flex w-full items-start gap-3.5 rounded-lg border p-3.5 text-left transition-colors ${
                    step.completed
                      ? "border-[#A7F3D0] bg-[#ECFDF5]/60"
                      : "border-[#E2E8F0] bg-[#FFFFFF] hover:bg-[#F8FAFC]"
                  }`}
                >
                  <div
                    className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md border text-[11px] font-semibold ${
                      step.completed
                        ? "border-[#059669] bg-[#059669] text-white"
                        : "border-[#CBD5E1] bg-[#F8FAFC] text-[#475569]"
                    }`}
                  >
                    {step.completed ? (
                      <Check className="h-3.5 w-3.5" strokeWidth={2.5} />
                    ) : (
                      <span className="tabular-mono">{step.number}</span>
                    )}
                  </div>
                  <div className="min-w-0">
                    <div
                      className={`text-[13px] font-semibold ${
                        step.completed ? "text-[#065F46]" : "text-[#0F172A]"
                      }`}
                    >
                      {step.title}
                    </div>
                    <div className="mt-0.5 text-[12px] text-[#64748B]">
                      {step.description}
                    </div>
                  </div>
                </button>
              ))}
            </div>

            <div className="mt-auto flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] pt-4">
              <div className="tabular-mono text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                {selectedIncident.acknowledged
                  ? `Acknowledged at ${selectedIncident.acknowledgedAt}`
                  : "Acknowledgment Pending"}
              </div>
              {selectedIncident.acknowledged ? (
                <span className="inline-flex items-center gap-1.5 rounded-md border border-[#A7F3D0] bg-[#ECFDF5] px-4 py-2 text-[13px] font-medium text-[#059669]">
                  <CheckCircle2 className="h-4 w-4" strokeWidth={1.75} />
                  <span>Dispatch acknowledged</span>
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => acknowledgeIncident(selectedIncident.id)}
                  className="inline-flex items-center gap-2 rounded-md bg-[#2563EB] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#1D4ED8]"
                >
                  <span>Acknowledge dispatch</span>
                  <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
                </button>
              )}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
