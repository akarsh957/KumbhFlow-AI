"use client";

import React, { useMemo, useState } from "react";
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
import { ArrowUpDown } from "lucide-react";
import { useTelemetry } from "@/context/TelemetryContext";
import { buildForecastSeries } from "@/lib/mockData";
import { riskLabel, riskStyles } from "@/lib/types";

export default function ForecastingPage() {
  const { sectors, corridors, scenario } = useTelemetry();
  const [horizon, setHorizon] = useState<15 | 30 | 60>(60);
  const [sortDesc, setSortDesc] = useState(true);

  const sangam = useMemo(
    () => sectors.find((s) => s.id === "GHAT_SANGAM_NOSE") ?? sectors[0],
    [sectors]
  );

  const chartData = useMemo(() => {
    const raw = buildForecastSeries(sangam.densityPsm, horizon, scenario);
    return raw.map((p) => ({
      ...p,
      ciRange: p.ciLow !== null && p.ciHigh !== null ? [p.ciLow, p.ciHigh] : null,
    }));
  }, [sangam.densityPsm, horizon, scenario]);

  const sortedCorridors = useMemo(() => {
    return [...corridors].sort((a, b) =>
      sortDesc ? b.forecast15mPsm - a.forecast15mPsm : a.forecast15mPsm - b.forecast15mPsm
    );
  }, [corridors, sortDesc]);

  const lastForecast = chartData[chartData.length - 1]?.forecast ?? sangam.densityPsm;

  return (
    <div className="mx-auto max-w-[1440px] space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tabular-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
            Field Operations / 02 Forecasting
          </div>
          <h1 className="mt-1 text-[24px] font-semibold tracking-tight text-[#0F172A]">
            Surge Forecasting
          </h1>
          <p className="mt-0.5 text-[13px] text-[#64748B]">
            Anticipate crowd pressure before critical thresholds are reached.
          </p>
        </div>

        <span className="tabular-mono inline-flex items-center gap-2 rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#059669]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#059669]" />
          Model Ready
        </span>
      </div>

      {/* Primary Card: Density Outlook */}
      <section className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[15px] font-semibold text-[#0F172A]">Density outlook</h2>
            <p className="text-[12px] text-[#64748B]">
              {sangam.name} • 15–60 min ML forecast
            </p>
          </div>

          <div className="inline-flex rounded-md border border-[#E2E8F0] bg-[#F1F5F9] p-0.5">
            {([15, 30, 60] as const).map((h) => (
              <button
                key={h}
                type="button"
                onClick={() => setHorizon(h)}
                className={`tabular-mono rounded px-3 py-1 text-[12px] font-medium transition-colors ${
                  horizon === h
                    ? "bg-[#FFFFFF] text-[#0F172A] shadow-xs"
                    : "text-[#64748B] hover:text-[#0F172A]"
                }`}
              >
                {h} min
              </button>
            ))}
          </div>
        </div>

        <div className="h-[320px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 16, right: 20, left: 0, bottom: 8 }}>
              <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="time"
                tick={{ fill: "#64748B", fontSize: 11, fontFamily: "var(--font-jetbrains-mono)" }}
                axisLine={{ stroke: "#E2E8F0" }}
                tickLine={false}
              />
              <YAxis
                domain={[0, 6]}
                tick={{ fill: "#64748B", fontSize: 11, fontFamily: "var(--font-jetbrains-mono)" }}
                axisLine={false}
                tickLine={false}
                unit=" p"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#FFFFFF",
                  border: "1px solid #E2E8F0",
                  borderRadius: "6px",
                  fontSize: "12px",
                  fontFamily: "var(--font-jetbrains-mono)",
                  boxShadow: "0 1px 2px rgba(15,23,42,0.06)",
                }}
              />
              <ReferenceLine
                y={2.0}
                stroke="#D97706"
                strokeDasharray="4 4"
                label={{
                  value: "2.0 Elevated",
                  position: "insideTopRight",
                  fill: "#D97706",
                  fontSize: 10,
                }}
              />
              <ReferenceLine
                y={4.0}
                stroke="#DC2626"
                strokeDasharray="4 4"
                label={{
                  value: "4.0 Critical",
                  position: "insideTopRight",
                  fill: "#DC2626",
                  fontSize: 10,
                }}
              />
              <ReferenceLine x="NOW" stroke="#94A3B8" strokeDasharray="3 3" />

              <Area
                type="monotone"
                dataKey="ciRange"
                fill="#BFDBFE"
                fillOpacity={0.38}
                stroke="none"
                name="95% prediction interval"
                connectNulls
              />
              <Line
                type="monotone"
                dataKey="observed"
                stroke="#0F172A"
                strokeWidth={2.25}
                dot={{ r: 3.5, fill: "#0F172A" }}
                name="Observed"
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="forecast"
                stroke="#2563EB"
                strokeWidth={2.25}
                strokeDasharray="5 4"
                dot={{ r: 3.5, fill: "#2563EB" }}
                name="ML forecast"
                connectNulls={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        {/* Chart Footer */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] pt-3 text-[12px]">
          <div className="flex flex-wrap items-center gap-5 text-[#475569]">
            <span className="inline-flex items-center gap-2">
              <span className="h-0.5 w-4 bg-[#0F172A]" />
              <span>Observed</span>
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="h-0 w-4 border-t-2 border-dashed border-[#2563EB]" />
              <span>ML forecast</span>
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="h-2.5 w-4 rounded-xs bg-[#BFDBFE]/70 border border-[#93C5FD]" />
              <span>95% prediction interval</span>
            </span>
          </div>
          <div className="tabular-mono text-[11px] font-medium text-[#475569]">
            +{horizon} MIN:{" "}
            <span className="font-semibold text-[#0F172A]">{lastForecast.toFixed(2)} p/m²</span>{" "}
            <span className="mx-2 text-[#CBD5E1]">|</span>
            NEXT MODEL UPDATE: <span className="text-[#0F172A]">04:52</span>
          </div>
        </div>
      </section>

      {/* Secondary Card: Corridor Velocity & Bottlenecks Table */}
      <section className="overflow-hidden rounded-lg border border-[#E2E8F0] bg-[#FFFFFF]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E8F0] px-5 py-4">
          <div>
            <h2 className="text-[15px] font-semibold text-[#0F172A]">
              Corridor velocity &amp; bottlenecks
            </h2>
            <p className="text-[12px] text-[#64748B]">
              Weidmann pedestrian flow decay with T+15 min projected density
            </p>
          </div>
          <button
            type="button"
            onClick={() => setSortDesc((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E2E8F0] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#475569] hover:bg-[#F8FAFC]"
          >
            <ArrowUpDown className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>Sort by forecast ({sortDesc ? "High → Low" : "Low → High"})</span>
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b border-[#E2E8F0] bg-[#F1F5F9] text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]">
                <th className="px-5 py-3">Corridor</th>
                <th className="px-4 py-3 text-right">Velocity</th>
                <th className="px-4 py-3 text-right">Now</th>
                <th className="px-4 py-3 text-right">+15 Min</th>
                <th className="px-4 py-3">Bottleneck</th>
                <th className="px-5 py-3">Sector</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {sortedCorridors.map((row) => {
                const st = riskStyles(row.bottleneck);
                return (
                  <tr key={row.id} className="transition-colors hover:bg-[#F8FAFC]">
                    <td className="px-5 py-3.5 font-medium text-[#0F172A]">{row.corridor}</td>
                    <td className="tabular-mono px-4 py-3.5 text-right text-[#475569]">
                      {row.velocityMps.toFixed(2)} m/s
                    </td>
                    <td className="tabular-mono px-4 py-3.5 text-right text-[#0F172A]">
                      {row.nowPsm.toFixed(2)} p/m²
                    </td>
                    <td className={`tabular-mono px-4 py-3.5 text-right font-semibold ${st.text}`}>
                      {row.forecast15mPsm.toFixed(2)} p/m²
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${st.border} ${st.bg} ${st.text}`}
                      >
                        {riskLabel(row.bottleneck)}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-[#64748B]">{row.sectorName}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
