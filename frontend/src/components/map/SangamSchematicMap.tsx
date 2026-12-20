"use client";

import React from "react";
import { SectorData, riskStyles } from "@/lib/types";

interface SangamSchematicMapProps {
  sectors: SectorData[];
  selectedSectorId: string | null;
  showDensityLayer: boolean;
  onSelectSector: (sectorId: string) => void;
}

export function SangamSchematicMap({
  sectors,
  selectedSectorId,
  showDensityLayer,
  onSelectSector,
}: SangamSchematicMapProps) {
  return (
    <div className="relative flex flex-col">
      <div className="overflow-hidden rounded-md border border-[#E2E8F0] bg-[#F8FAFC]">
        <svg
          viewBox="0 0 800 480"
          className="h-[430px] w-full select-none"
          role="img"
          aria-label="Prayagraj Ganga–Yamuna Sangam operational sector schematic"
        >
          {/* Subtle cartographic grid */}
          <defs>
            <pattern id="op-grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path
                d="M 40 0 L 0 0 0 40"
                fill="none"
                stroke="#E2E8F0"
                strokeWidth="0.6"
                opacity="0.7"
              />
            </pattern>
          </defs>
          <rect width="800" height="480" fill="#F8FAFC" />
          <rect width="800" height="480" fill="url(#op-grid)" />

          {/* River Ganga (flowing from North-West to East) */}
          <path
            d="M 0 112 C 180 120, 320 118, 438 142 C 556 166, 650 238, 800 286 L 800 344 C 638 292, 540 218, 430 194 C 310 168, 175 170, 0 162 Z"
            fill="#DCEBFA"
            stroke="#BFDBFE"
            strokeWidth="1"
          />

          {/* River Yamuna (flowing from South-West into Sangam confluence) */}
          <path
            d="M 0 364 C 145 344, 290 336, 442 324 C 542 316, 646 296, 800 318 L 800 356 C 646 336, 542 356, 442 364 C 290 376, 145 384, 0 404 Z"
            fill="#D6E6F7"
            stroke="#BFDBFE"
            strokeWidth="1"
          />

          {/* River Labels */}
          <text
            x="230"
            y="102"
            fill="#6082A8"
            fontSize="11"
            fontWeight="600"
            letterSpacing="0.22em"
            className="font-mono"
          >
            GANGA
          </text>
          <text
            x="306"
            y="388"
            fill="#6082A8"
            fontSize="11"
            fontWeight="600"
            letterSpacing="0.22em"
            className="font-mono"
          >
            YAMUNA
          </text>

          {/* Directed corridor flow lines */}
          <g stroke="#64748B" strokeWidth="1.4" fill="none" strokeDasharray="4 4" opacity="0.7">
            <line x1="142" y1="222" x2="170" y2="210" />
            <line x1="316" y1="186" x2="342" y2="180" />
            <line x1="458" y1="176" x2="574" y2="212" />
            <line x1="422" y1="214" x2="472" y2="246" />
            <line x1="418" y1="316" x2="452" y2="288" />
            <line x1="540" y1="128" x2="604" y2="182" />
            <line x1="560" y1="310" x2="584" y2="362" />
          </g>

          {/* Cobalt Emergency Clearance Lane */}
          <path
            d="M 272 374 L 352 374 L 418 352 L 502 396"
            fill="none"
            stroke="#2563EB"
            strokeWidth="2.5"
            strokeLinecap="round"
            opacity="0.9"
          />

          {/* Interactive Sector Polygons */}
          {sectors.map((sector) => {
            const st = riskStyles(sector.risk);
            const isSelected = selectedSectorId === sector.id;
            const fillColor = showDensityLayer ? st.fill : "#FFFFFF";
            const strokeColor = isSelected ? "#0F172A" : showDensityLayer ? st.stroke : "#94A3B8";
            const strokeWidth = isSelected ? 2.4 : 1.4;

            return (
              <g
                key={sector.id}
                onClick={() => onSelectSector(sector.id)}
                className="cursor-pointer"
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectSector(sector.id);
                  }
                }}
                aria-label={`${sector.name}, density ${sector.densityPsm.toFixed(2)} persons per square meter`}
              >
                {sector.points ? (
                  <polygon
                    points={sector.points}
                    fill={fillColor}
                    fillOpacity={showDensityLayer ? 0.92 : 0.95}
                    stroke={strokeColor}
                    strokeWidth={strokeWidth}
                    className="sector-poly"
                  />
                ) : sector.rect ? (
                  <rect
                    x={sector.rect.x}
                    y={sector.rect.y}
                    width={sector.rect.w}
                    height={sector.rect.h}
                    rx={sector.rect.rx ?? 4}
                    fill={fillColor}
                    fillOpacity={showDensityLayer ? 0.92 : 0.95}
                    stroke={strokeColor}
                    strokeWidth={strokeWidth}
                    className="sector-poly"
                  />
                ) : null}

                {/* Sector Label */}
                <text
                  x={sector.labelPos.x}
                  y={sector.labelPos.y - (sector.zoneType === "BRIDGE" ? 0 : 6)}
                  textAnchor="middle"
                  dominantBaseline="middle"
                  fill="#0F172A"
                  fontSize={sector.zoneType === "BRIDGE" ? "9.5" : "11"}
                  fontWeight="600"
                  letterSpacing={sector.zoneType === "BRIDGE" ? "0.04em" : "0"}
                >
                  {sector.shortName}
                </text>

                {/* Density Pill Text (non-bridge polygons) */}
                {sector.zoneType !== "BRIDGE" && (
                  <text
                    x={sector.labelPos.x}
                    y={sector.labelPos.y + 11}
                    textAnchor="middle"
                    dominantBaseline="middle"
                    fill={showDensityLayer ? st.stroke : "#475569"}
                    fontSize="10.5"
                    fontWeight="600"
                    className="tabular-mono"
                  >
                    {sector.densityPsm.toFixed(2)} p/m²
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Bottom-left Legend Bar */}
      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-[12px] text-[#475569]">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-[#059669] bg-[#ECFDF5]" />
          <span>Safe &lt; 2.0</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-[#D97706] bg-[#FFFBEB]" />
          <span>Elevated 2.0–3.99</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-[#DC2626] bg-[#FEF2F2]" />
          <span>Critical &gt;= 4.0</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-0.5 w-4 rounded-full bg-[#2563EB]" />
          <span>Emergency lane</span>
        </span>
      </div>
    </div>
  );
}
