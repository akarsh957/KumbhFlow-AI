export type RiskLevel = "SAFE" | "ELEVATED" | "CRITICAL";

export type ScenarioId =
  | "NORMAL_FLOW"
  | "SHAHI_SNAN_SURGE"
  | "PONTOON_BRIDGE_BLOCKAGE"
  | "PLUS_5K_SURGE";

export type ConnectionMode = "LIVE" | "RECONNECTING" | "SANDBOX";

export interface SectorData {
  id: string;
  name: string;
  shortName: string;
  subLabel: string;
  zoneType: "GHAT" | "BRIDGE" | "JUNCTION" | "HOLDING" | "TRANSIT" | "MEDICAL";
  headcount: number;
  safeCapacity: number;
  criticalCapacity: number;
  densityPsm: number;
  velocityMps: number;
  inflowPerMin: number;
  outflowPerMin: number;
  risk: RiskLevel;
  advisory: string;
  /** Schematic polygon points inside 800x480 SVG viewBox */
  points?: string;
  rect?: { x: number; y: number; w: number; h: number; rx?: number };
  labelPos: { x: number; y: number };
}

export interface CorridorRow {
  id: string;
  corridor: string;
  sectorId: string;
  sectorName: string;
  velocityMps: number;
  nowPsm: number;
  forecast15mPsm: number;
  bottleneck: RiskLevel;
}

export interface ForecastPoint {
  time: string;
  minutes: number;
  observed: number | null;
  forecast: number | null;
  ciLow: number | null;
  ciHigh: number | null;
}

export interface IncidentItem {
  id: string;
  code: string;
  sectorId: string;
  sectorName: string;
  title: string;
  metricDetail: string;
  severity: "CRITICAL" | "ELEVATED";
  triggerRule: string;
  triggeredAt: string;
  acknowledged: boolean;
  acknowledgedAt?: string;
  sopSteps: {
    number: string;
    title: string;
    description: string;
    completed: boolean;
  }[];
}

export interface RouteComparisonOption {
  id: "direct" | "ai";
  label: string;
  badge: string;
  distanceKm: number;
  durationMin: number;
  peakDensityPsm: number;
  summary: string;
  pathNodes: string[];
  /** Schematic polyline points in 680x360 SVG viewBox */
  svgPoints: string;
  color: string;
}

export interface SystemHealth {
  sseStream: "Connected" | "Reconnecting" | "Offline";
  postgis: "Healthy" | "Standby";
  networkx: "Ready" | "Rebuilding";
}

export function densityToRisk(density: number): RiskLevel {
  if (density >= 4.0) return "CRITICAL";
  if (density >= 2.0) return "ELEVATED";
  return "SAFE";
}

export function riskLabel(risk: RiskLevel): string {
  if (risk === "CRITICAL") return "Critical";
  if (risk === "ELEVATED") return "Elevated";
  return "Safe";
}

export function riskStyles(risk: RiskLevel): {
  text: string;
  bg: string;
  border: string;
  dot: string;
  fill: string;
  stroke: string;
} {
  if (risk === "CRITICAL") {
    return {
      text: "text-[#DC2626]",
      bg: "bg-[#FEF2F2]",
      border: "border-[#FECACA]",
      dot: "bg-[#DC2626]",
      fill: "#FEE2E2",
      stroke: "#DC2626",
    };
  }
  if (risk === "ELEVATED") {
    return {
      text: "text-[#D97706]",
      bg: "bg-[#FFFBEB]",
      border: "border-[#FDE68A]",
      dot: "bg-[#D97706]",
      fill: "#FEF3C7",
      stroke: "#D97706",
    };
  }
  return {
    text: "text-[#059669]",
    bg: "bg-[#ECFDF5]",
    border: "border-[#A7F3D0]",
    dot: "bg-[#059669]",
    fill: "#D1FAE5",
    stroke: "#059669",
  };
}
