"use client";

import React from "react";

export function MiniSafeGhatMap({
  destinationLabel = "ARAIL GHAT",
}: {
  destinationLabel?: string;
}) {
  return (
    <div className="overflow-hidden rounded-md border border-[#E2E8F0] bg-[#F8FAFC]">
      <svg viewBox="0 0 320 128" className="h-[120px] w-full select-none" role="img" aria-label="Walking path to Arail Ghat">
        <rect width="320" height="128" fill="#F8FAFC" />
        {/* River band */}
        <path
          d="M 0 54 C 95 42, 200 66, 320 48 L 320 74 C 200 92, 95 68, 0 80 Z"
          fill="#DCEBFA"
        />
        {/* Safe Ghat Area */}
        <rect x="214" y="80" width="84" height="32" rx="5" fill="#ECFDF5" stroke="#A7F3D0" strokeWidth="1" />
        {/* Blue walking path */}
        <path
          d="M 44 96 L 122 96 L 166 72 L 222 96"
          fill="none"
          stroke="#2563EB"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {/* YOU marker */}
        <circle cx="44" cy="96" r="6" fill="#0F172A" stroke="#FFFFFF" strokeWidth="2" />
        <text x="44" y="83" textAnchor="middle" fill="#0F172A" fontSize="8.5" fontWeight="700" className="font-mono">
          YOU
        </text>
        {/* Destination marker */}
        <circle cx="222" cy="96" r="5.5" fill="#059669" stroke="#FFFFFF" strokeWidth="1.5" />
        <text x="256" y="100" textAnchor="middle" fill="#065F46" fontSize="8.5" fontWeight="700" className="font-mono">
          {destinationLabel}
        </text>
      </svg>
    </div>
  );
}
