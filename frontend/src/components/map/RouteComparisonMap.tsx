"use client";

import React from "react";
import { RouteComparisonOption } from "@/lib/types";

interface RouteComparisonMapProps {
  routes: RouteComparisonOption[];
  selectedRouteId: "direct" | "ai";
  originLabel: string;
  destinationLabel: string;
  onSelectRoute: (id: "direct" | "ai") => void;
}

export function RouteComparisonMap({
  routes,
  selectedRouteId,
  originLabel,
  destinationLabel,
  onSelectRoute,
}: RouteComparisonMapProps) {
  const direct = routes.find((r) => r.id === "direct");
  const ai = routes.find((r) => r.id === "ai");

  return (
    <div className="flex flex-col">
      <div className="overflow-hidden rounded-md border border-[#E2E8F0] bg-[#F8FAFC]">
        <svg
          viewBox="0 0 680 360"
          className="h-[310px] w-full select-none"
          role="img"
          aria-label={`Route comparison schematic from ${originLabel} to ${destinationLabel}`}
        >
          <defs>
            <pattern id="rt-grid" width="36" height="36" patternUnits="userSpaceOnUse">
              <path d="M 36 0 L 0 0 0 36" fill="none" stroke="#E2E8F0" strokeWidth="0.6" opacity="0.7" />
            </pattern>
          </defs>
          <rect width="680" height="360" fill="#F8FAFC" />
          <rect width="680" height="360" fill="url(#rt-grid)" />

          {/* Ganga & Yamuna Channels */}
          <path
            d="M 0 118 C 190 120, 340 132, 680 218 L 680 256 C 340 172, 190 162, 0 158 Z"
            fill="#DCEBFA"
          />
          <path
            d="M 0 264 C 220 252, 410 236, 680 256 L 680 292 C 410 272, 220 288, 0 302 Z"
            fill="#D6E6F7"
          />

          {/* Congested Zone Highlight (Pontoon Bridge 2 / Sangam Nose) */}
          <ellipse
            cx="370"
            cy="214"
            rx="54"
            ry="32"
            fill="#FEF2F2"
            stroke="#FECACA"
            strokeWidth="1.2"
          />
          <text x="370" y="210" textAnchor="middle" fill="#DC2626" fontSize="9.5" fontWeight="600">
            CONGESTED
          </text>
          <text x="370" y="222" textAnchor="middle" fill="#DC2626" fontSize="9" className="tabular-mono">
            3.84 p/m²
          </text>

          {/* Parade Ground Safe Node */}
          <rect
            x="148"
            y="96"
            width="102"
            height="42"
            rx="5"
            fill="#ECFDF5"
            stroke="#A7F3D0"
            strokeWidth="1.2"
          />
          <text x="199" y="114" textAnchor="middle" fill="#065F46" fontSize="9.5" fontWeight="600">
            Parade Ground
          </text>
          <text x="199" y="127" textAnchor="middle" fill="#059669" fontSize="8.5" className="tabular-mono">
            1.48 p/m²
          </text>

          {/* Direct Route (Dashed Amber/Red) */}
          {direct && (
            <polyline
              points={direct.svgPoints}
              fill="none"
              stroke={direct.color}
              strokeWidth={selectedRouteId === "direct" ? 4 : 2.5}
              strokeDasharray="6 6"
              strokeLinecap="round"
              strokeLinejoin="round"
              opacity={selectedRouteId === "direct" ? 1 : 0.72}
              className="cursor-pointer transition-opacity"
              onClick={() => onSelectRoute("direct")}
            />
          )}

          {/* AI Reroute (Bold Solid Cobalt Blue) */}
          {ai && (
            <polyline
              points={ai.svgPoints}
              fill="none"
              stroke="#2563EB"
              strokeWidth={selectedRouteId === "ai" ? 4.5 : 3}
              strokeLinecap="round"
              strokeLinejoin="round"
              opacity={selectedRouteId === "ai" ? 1 : 0.65}
              className="cursor-pointer transition-opacity"
              onClick={() => onSelectRoute("ai")}
            />
          )}

          {/* Origin Marker */}
          <circle cx="78" cy="162" r="7" fill="#FFFFFF" stroke="#0F172A" strokeWidth="2.5" />
          <text x="78" y="146" textAnchor="middle" fill="#0F172A" fontSize="10.5" fontWeight="600">
            {originLabel}
          </text>

          {/* Destination Marker */}
          <circle cx="548" cy="274" r="7.5" fill="#2563EB" stroke="#FFFFFF" strokeWidth="2" />
          <text x="548" y="297" textAnchor="middle" fill="#0F172A" fontSize="10.5" fontWeight="600">
            {destinationLabel}
          </text>
        </svg>
      </div>

      {/* Legend */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[12px] text-[#475569]">
        <div className="flex items-center gap-5">
          <span className="inline-flex items-center gap-2">
            <span className="h-0.5 w-5 rounded bg-[#2563EB]" />
            <span className="font-medium text-[#0F172A]">AI reroute (recommended)</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="h-0 w-5 border-t-2 border-dashed border-[#D97706]" />
            <span>Direct route (congested)</span>
          </span>
        </div>
        <span className="tabular-mono text-[11px] text-[#64748B]">
          Click either line to inspect
        </span>
      </div>
    </div>
  );
}
