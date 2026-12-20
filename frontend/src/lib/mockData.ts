import {
  CorridorRow,
  ForecastPoint,
  IncidentItem,
  RouteComparisonOption,
  ScenarioId,
  SectorData,
  densityToRisk,
} from "./types";

export const SCENARIO_META: Record<
  ScenarioId,
  { label: string; shortLabel: string; description: string; footfallMult: number }
> = {
  NORMAL_FLOW: {
    label: "Normal Flow",
    shortLabel: "Normal Flow",
    description: "Baseline Prayagraj Sangam circulation across all 24 monitored sectors.",
    footfallMult: 1.0,
  },
  SHAHI_SNAN_SURGE: {
    label: "Shahi Snan Surge",
    shortLabel: "Shahi Snan Surge",
    description: "3.5× royal bathing wave driving heavy inbound flow to Sangam Nose Ghat.",
    footfallMult: 1.42,
  },
  PONTOON_BRIDGE_BLOCKAGE: {
    label: "Pontoon Bridge 2 Bottleneck",
    shortLabel: "Bridge 2 Bottleneck",
    description: "90% throughput reduction on Pontoon Bridge 2 triggering Yamuna-side queue buildup.",
    footfallMult: 1.18,
  },
  PLUS_5K_SURGE: {
    label: "+5k Surge",
    shortLabel: "+5k Surge",
    description: "Instantaneous +5,000 pilgrim impulse injected at Sangam Nose Ghat.",
    footfallMult: 1.06,
  },
};

export const INITIAL_SECTORS: SectorData[] = [
  {
    id: "GHAT_SANGAM_NOSE",
    name: "Sangam Nose Ghat",
    shortName: "Sangam Nose Ghat",
    subLabel: "Southern approach",
    zoneType: "GHAT",
    headcount: 26840,
    safeCapacity: 12500,
    criticalCapacity: 25000,
    densityPsm: 4.28,
    velocityMps: 0.34,
    inflowPerMin: 1420,
    outflowPerMin: 890,
    risk: "CRITICAL",
    advisory:
      "Primary bathing confluence has breached the 4.0 p/m² threshold. Activate gate holding on the southern approach and divert inbound streams via Parade Ground connectors to Arail Ghat.",
    points: "438,242 548,224 584,300 472,318",
    labelPos: { x: 512, y: 271 },
  },
  {
    id: "BRIDGE_PONTOON_2",
    name: "Pontoon Bridge 2",
    shortName: "PONTOON BRIDGE 2",
    subLabel: "Yamuna crossing",
    zoneType: "BRIDGE",
    headcount: 9120,
    safeCapacity: 4750,
    criticalCapacity: 9500,
    densityPsm: 3.84,
    velocityMps: 0.46,
    inflowPerMin: 980,
    outflowPerMin: 610,
    risk: "ELEVATED",
    advisory:
      "Walking speed has slowed below 0.5 m/s on the Yamuna crossing. Monitor bidirectional separation and restrict heavy cart movement until density recedes below 3.0 p/m².",
    rect: { x: 356, y: 316, w: 124, h: 36, rx: 4 },
    labelPos: { x: 418, y: 334 },
  },
  {
    id: "INT_KALI_SADAK_CHOWK",
    name: "Kali Sadak Chowk",
    shortName: "Kali Sadak Chowk",
    subLabel: "North junction",
    zoneType: "JUNCTION",
    headcount: 13272,
    safeCapacity: 8400,
    criticalCapacity: 16800,
    densityPsm: 3.16,
    velocityMps: 0.62,
    inflowPerMin: 860,
    outflowPerMin: 710,
    risk: "ELEVATED",
    advisory:
      "Funnel intersection carrying spillover from Parade Ground. Keep lateral release lanes open toward Sector 3 holding enclosure.",
    points: "340,148 456,140 462,212 346,216",
    labelPos: { x: 400, y: 179 },
  },
  {
    id: "INT_TRIVENI_MARG_CROSS",
    name: "Triveni Marg",
    shortName: "Triveni Marg",
    subLabel: "East corridor",
    zoneType: "JUNCTION",
    headcount: 10374,
    safeCapacity: 7600,
    criticalCapacity: 15200,
    densityPsm: 2.73,
    velocityMps: 0.74,
    inflowPerMin: 640,
    outflowPerMin: 600,
    risk: "ELEVATED",
    advisory:
      "Sustained eastbound flow toward the confluence. Digital signage recommending staggered 5-minute entry intervals is active.",
    points: "566,186 692,168 708,242 586,258",
    labelPos: { x: 638, y: 214 },
  },
  {
    id: "HOLDING_PARADE_GROUND",
    name: "Parade Ground",
    shortName: "Parade Ground",
    subLabel: "Central holding buffer",
    zoneType: "HOLDING",
    headcount: 58640,
    safeCapacity: 85000,
    criticalCapacity: 170000,
    densityPsm: 1.48,
    velocityMps: 1.12,
    inflowPerMin: 790,
    outflowPerMin: 740,
    risk: "SAFE",
    advisory:
      "Ample buffer capacity remaining. Ready to absorb up to 26,000 redirected pilgrims during Shahi Snan peak waves.",
    points: "162,146 310,136 320,248 176,262",
    labelPos: { x: 240, y: 199 },
  },
  {
    id: "TRANSIT_PRAYAGRAJ_JN",
    name: "Prayagraj Jn",
    shortName: "Prayagraj Jn",
    subLabel: "Western railway hub",
    zoneType: "TRANSIT",
    headcount: 31200,
    safeCapacity: 35000,
    criticalCapacity: 70000,
    densityPsm: 1.32,
    velocityMps: 1.18,
    inflowPerMin: 710,
    outflowPerMin: 685,
    risk: "SAFE",
    advisory:
      "Rail arrival platforms clearing smoothly along the Grand Trunk arterial road into Parade Ground.",
    rect: { x: 34, y: 186, w: 108, h: 72, rx: 6 },
    labelPos: { x: 88, y: 222 },
  },
  {
    id: "GHAT_RAM_GHAT",
    name: "Ram Ghat",
    shortName: "Ram Ghat",
    subLabel: "Northern overflow bank",
    zoneType: "GHAT",
    headcount: 14920,
    safeCapacity: 18000,
    criticalCapacity: 36000,
    densityPsm: 1.66,
    velocityMps: 1.04,
    inflowPerMin: 480,
    outflowPerMin: 490,
    risk: "SAFE",
    advisory:
      "Northern bathing bank operating comfortably below safe capacity. Suitable for overflow diversion.",
    points: "446,56 592,50 606,126 462,134",
    labelPos: { x: 526, y: 92 },
  },
  {
    id: "GHAT_ARAIL_GHAT",
    name: "Arail Ghat",
    shortName: "Arail Ghat",
    subLabel: "South bank safe zone",
    zoneType: "GHAT",
    headcount: 12460,
    safeCapacity: 22000,
    criticalCapacity: 44000,
    densityPsm: 1.24,
    velocityMps: 1.22,
    inflowPerMin: 390,
    outflowPerMin: 410,
    risk: "SAFE",
    advisory:
      "Lowest-density bathing bank near your sector. Recommended primary diversion target for pilgrims bypassing Sangam Nose.",
    points: "496,368 676,352 692,434 510,446",
    labelPos: { x: 594, y: 399 },
  },
  {
    id: "CAMP_SECTOR_4_MEDICAL",
    name: "Medical Triage",
    shortName: "Medical Triage",
    subLabel: "Emergency response base",
    zoneType: "MEDICAL",
    headcount: 2410,
    safeCapacity: 6500,
    criticalCapacity: 13000,
    densityPsm: 0.74,
    velocityMps: 1.32,
    inflowPerMin: 60,
    outflowPerMin: 55,
    risk: "SAFE",
    advisory:
      "Rapid medical triage units staffed and ready. Direct Cobalt emergency clearance lanes verified clear.",
    rect: { x: 146, y: 342, w: 126, h: 64, rx: 6 },
    labelPos: { x: 209, y: 374 },
  },
];

export const INITIAL_CORRIDORS: CorridorRow[] = [
  {
    id: "CORR_SANGAM_APPROACH",
    corridor: "Sangam Nose approach",
    sectorId: "GHAT_SANGAM_NOSE",
    sectorName: "Sangam Nose Ghat",
    velocityMps: 0.34,
    nowPsm: 4.28,
    forecast15mPsm: 4.52,
    bottleneck: "CRITICAL",
  },
  {
    id: "CORR_PONTOON_2",
    corridor: "Pontoon Bridge 2",
    sectorId: "BRIDGE_PONTOON_2",
    sectorName: "Pontoon Bridge 2",
    velocityMps: 0.46,
    nowPsm: 3.84,
    forecast15mPsm: 4.08,
    bottleneck: "CRITICAL",
  },
  {
    id: "CORR_KALI_SADAK",
    corridor: "Kali Sadak connector",
    sectorId: "INT_KALI_SADAK_CHOWK",
    sectorName: "Kali Sadak Chowk",
    velocityMps: 0.62,
    nowPsm: 3.16,
    forecast15mPsm: 3.44,
    bottleneck: "ELEVATED",
  },
  {
    id: "CORR_TRIVENI_MARG",
    corridor: "Triveni Marg",
    sectorId: "INT_TRIVENI_MARG_CROSS",
    sectorName: "Triveni Marg",
    velocityMps: 0.74,
    nowPsm: 2.73,
    forecast15mPsm: 2.91,
    bottleneck: "ELEVATED",
  },
  {
    id: "CORR_ARAIL_APPROACH",
    corridor: "Arail approach",
    sectorId: "GHAT_ARAIL_GHAT",
    sectorName: "Arail Ghat",
    velocityMps: 1.22,
    nowPsm: 1.24,
    forecast15mPsm: 1.38,
    bottleneck: "SAFE",
  },
];

export const INITIAL_INCIDENTS: IncidentItem[] = [
  {
    id: "inc-041",
    code: "INC-041",
    sectorId: "GHAT_SANGAM_NOSE",
    sectorName: "Sangam Nose Ghat",
    title: "Density threshold exceeded 4.28 p/m²",
    metricDetail: "Sustained 4.28 p/m² reading for 6 min • Inflow +530 p/min",
    severity: "CRITICAL",
    triggerRule: "TRIGGER >= 4.0 p/m²",
    triggeredAt: "10:36:14 IST",
    acknowledged: false,
    sopSteps: [
      {
        number: "01",
        title: "Verify the density reading",
        description: "Cross-check camera and ground-team observations.",
        completed: true,
      },
      {
        number: "02",
        title: "Confirm holding area readiness",
        description: "Coordinate with the Parade Ground marshal.",
        completed: true,
      },
      {
        number: "03",
        title: "Request supervisor approval",
        description: "Confirm access for medical and emergency teams.",
        completed: false,
      },
      {
        number: "04",
        title: "Dispatch gate-control team",
        description: "Send the approved instruction and record acknowledgment.",
        completed: false,
      },
    ],
  },
  {
    id: "inc-042",
    code: "INC-042",
    sectorId: "BRIDGE_PONTOON_2",
    sectorName: "Pontoon Bridge 2",
    title: "Walking speed below 0.5 m/s",
    metricDetail: "Avg velocity 0.46 m/s • Yamuna crossing queue lengthening",
    severity: "ELEVATED",
    triggerRule: "TRIGGER < 0.5 m/s",
    triggeredAt: "10:39:02 IST",
    acknowledged: false,
    sopSteps: [
      {
        number: "01",
        title: "Verify bridge lane separation",
        description: "Inspect CCTV feed at both Yamuna abutments.",
        completed: true,
      },
      {
        number: "02",
        title: "Throttle inbound crossing",
        description: "Hold northern queue in 3-minute pulses via barrier marshals.",
        completed: false,
      },
      {
        number: "03",
        title: "Update dynamic signage",
        description: "Switch boards to display Parade Ground → Arail Ghat bypass.",
        completed: false,
      },
      {
        number: "04",
        title: "Log speed recovery",
        description: "Confirm velocity returns above 0.85 m/s before reopening.",
        completed: false,
      },
    ],
  },
];

export function buildForecastSeries(
  baseDensity: number,
  horizonMinutes: 15 | 30 | 60,
  scenario: ScenarioId
): ForecastPoint[] {
  const slope =
    scenario === "SHAHI_SNAN_SURGE"
      ? 0.014
      : scenario === "PONTOON_BRIDGE_BLOCKAGE"
      ? 0.008
      : scenario === "PLUS_5K_SURGE"
      ? 0.011
      : -0.003;

  const history: ForecastPoint[] = [
    { time: "-30m", minutes: -30, observed: Number(Math.max(0.8, baseDensity - 0.92).toFixed(2)), forecast: null, ciLow: null, ciHigh: null },
    { time: "-20m", minutes: -20, observed: Number(Math.max(0.9, baseDensity - 0.61).toFixed(2)), forecast: null, ciLow: null, ciHigh: null },
    { time: "-10m", minutes: -10, observed: Number(Math.max(1.0, baseDensity - 0.28).toFixed(2)), forecast: null, ciLow: null, ciHigh: null },
    {
      time: "NOW",
      minutes: 0,
      observed: Number(baseDensity.toFixed(2)),
      forecast: Number(baseDensity.toFixed(2)),
      ciLow: Number(baseDensity.toFixed(2)),
      ciHigh: Number(baseDensity.toFixed(2)),
    },
  ];

  const futureMarks = [15, 30, 45, 60].filter((m) => m <= horizonMinutes);
  for (const m of futureMarks) {
    // Realistic peak-and-taper curve centered around 4.10 at +60m in normal flow
    const raw =
      scenario === "NORMAL_FLOW"
        ? baseDensity + (m === 15 ? 0.16 : m === 30 ? 0.08 : m === 45 ? -0.08 : -0.18)
        : baseDensity + slope * m + Math.sin(m / 18) * 0.12;
    const val = Number(Math.min(5.4, Math.max(0.9, raw)).toFixed(2));
    const spread = Number((0.18 + (m / 60) * 0.34).toFixed(2));
    history.push({
      time: `+${m}m`,
      minutes: m,
      observed: null,
      forecast: val,
      ciLow: Number(Math.max(0.4, val - spread).toFixed(2)),
      ciHigh: Number(Math.min(5.8, val + spread).toFixed(2)),
    });
  }

  return history;
}

export const DEFAULT_ROUTES: Record<"PILGRIM" | "EMERGENCY", RouteComparisonOption[]> = {
  PILGRIM: [
    {
      id: "direct",
      label: "Direct route",
      badge: "CURRENT",
      distanceKm: 3.2,
      durationMin: 42,
      peakDensityPsm: 3.84,
      summary: "Pontoon Bridge 2 crowding",
      pathNodes: ["Prayagraj Jn", "Kali Sadak Chowk", "Pontoon Bridge 2", "Arail Ghat"],
      svgPoints: "78,162 215,156 320,168 380,232 548,274",
      color: "#D97706",
    },
    {
      id: "ai",
      label: "AI reroute",
      badge: "RECOMMENDED",
      distanceKm: 3.8,
      durationMin: 34,
      peakDensityPsm: 1.73,
      summary: "Via Parade Ground connectors",
      pathNodes: ["Prayagraj Jn", "Parade Ground", "Medical Triage Loop", "Arail Ghat"],
      svgPoints: "78,162 178,118 272,226 368,292 548,274",
      color: "#2563EB",
    },
  ],
  EMERGENCY: [
    {
      id: "direct",
      label: "Direct route",
      badge: "CONGESTED",
      distanceKm: 2.9,
      durationMin: 14,
      peakDensityPsm: 4.28,
      summary: "Blocked at Sangam Nose approach",
      pathNodes: ["Prayagraj Jn", "Kali Sadak Chowk", "Sangam Nose", "Arail Ghat"],
      svgPoints: "78,162 215,156 385,180 460,210 548,274",
      color: "#DC2626",
    },
    {
      id: "ai",
      label: "AI reroute",
      badge: "PRIORITY LANE",
      distanceKm: 3.4,
      durationMin: 7,
      peakDensityPsm: 1.12,
      summary: "Cleared Cobalt emergency spur",
      pathNodes: ["Prayagraj Jn", "Medical Triage", "South Embankment", "Arail Ghat"],
      svgPoints: "78,162 156,262 320,308 456,304 548,274",
      color: "#2563EB",
    },
  ],
};

export function applyScenarioToSectors(
  sectors: SectorData[],
  scenario: ScenarioId
): SectorData[] {
  return sectors.map((s) => {
    let density = s.densityPsm;
    if (scenario === "NORMAL_FLOW") {
      const base = INITIAL_SECTORS.find((b) => b.id === s.id);
      if (base) density = base.densityPsm;
    } else if (scenario === "SHAHI_SNAN_SURGE") {
      const base = INITIAL_SECTORS.find((b) => b.id === s.id);
      density = Number(((base?.densityPsm ?? s.densityPsm) * 1.24).toFixed(2));
    } else if (scenario === "PONTOON_BRIDGE_BLOCKAGE") {
      const base = INITIAL_SECTORS.find((b) => b.id === s.id);
      density =
        s.id === "BRIDGE_PONTOON_2"
          ? 4.62
          : s.id === "GHAT_SANGAM_NOSE"
          ? 4.55
          : Number(((base?.densityPsm ?? s.densityPsm) * 1.08).toFixed(2));
    } else if (scenario === "PLUS_5K_SURGE") {
      if (s.id === "GHAT_SANGAM_NOSE") {
        density = Number(Math.min(5.6, s.densityPsm + 0.64).toFixed(2));
      }
    }
    const velocity = Number(Math.max(0.18, Math.min(1.38, 1.38 * Math.exp(-0.34 * density))).toFixed(2));
    const headcount = Math.round(density * (s.safeCapacity / 2));
    return {
      ...s,
      densityPsm: density,
      velocityMps: velocity,
      headcount,
      risk: densityToRisk(density),
    };
  });
}
