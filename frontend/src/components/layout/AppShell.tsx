"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Map,
  TrendingUp,
  Route,
  ShieldAlert,
  Smartphone,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronDown,
  Shield,
  Check,
  Clock,
  FlaskConical,
} from "lucide-react";
import { useTelemetry } from "@/context/TelemetryContext";
import { SCENARIO_META } from "@/lib/mockData";
import { ScenarioId } from "@/lib/types";

const NAV_ITEMS = [
  { href: "/overview", label: "Live Sector Map", icon: Map },
  { href: "/forecasting", label: "Surge Forecasting", icon: TrendingUp },
  { href: "/routing", label: "Dynamic Routing", icon: Route },
  { href: "/incidents", label: "Incident Watchdog", icon: ShieldAlert, hasBadge: true },
  { href: "/pilgrim-app", label: "Pilgrim Companion", icon: Smartphone },
];

const ROUTE_TITLES: Record<string, string> = {
  "/overview": "Live Sector Map",
  "/forecasting": "Surge Forecasting",
  "/routing": "Dynamic Routing",
  "/incidents": "Incident Watchdog",
  "/pilgrim-app": "Pilgrim Companion",
};

const SCENARIO_LIST: ScenarioId[] = [
  "NORMAL_FLOW",
  "SHAHI_SNAN_SURGE",
  "PONTOON_BRIDGE_BLOCKAGE",
  "PLUS_5K_SURGE",
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    scenario,
    triggerScenario,
    openIncidentCount,
    systemHealth,
    connectionMode,
  } = useTelemetry();

  const [collapsed, setCollapsed] = useState(false);
  const [sandboxOpen, setSandboxOpen] = useState(false);
  const [istClock, setIstClock] = useState("10:42:08 IST");
  const popoverRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const tick = () => {
      const now = new Date();
      setIstClock(
        `${now.toLocaleTimeString("en-IN", {
          timeZone: "Asia/Kolkata",
          hour12: false,
        })} IST`
      );
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    const onOutside = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        setSandboxOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  const currentTitle = ROUTE_TITLES[pathname] || "Live Sector Map";

  const statusDot = (status: string) => {
    if (status === "Connected" || status === "Healthy" || status === "Ready") {
      return "bg-[#10B981]";
    }
    if (status === "Reconnecting" || status === "Standby" || status === "Rebuilding") {
      return "bg-[#F59E0B]";
    }
    return "bg-[#EF4444]";
  };

  return (
    <div className="flex min-h-screen w-full bg-[#F8FAFC] text-[#0F172A]">
      {/* Left Navigation Sidebar */}
      <aside
        className={`sticky top-0 flex h-screen shrink-0 flex-col border-r border-[#1E293B] bg-[#0B1526] text-slate-200 transition-[width] duration-200 ${
          collapsed ? "w-[68px]" : "w-[240px]"
        }`}
      >
        {/* Brand Header */}
        <div
          className={`flex h-[60px] shrink-0 items-center border-b border-[#1E293B] ${
            collapsed ? "justify-center px-2" : "gap-3 px-4"
          }`}
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#1E3A5F] bg-[#162542] text-[#38BDF8]">
            <Shield className="h-4 w-4" strokeWidth={1.75} />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-[14px] font-semibold tracking-tight text-white">
                KumbhFlow AI
              </div>
              <div className="tabular-mono truncate text-[10px] tracking-[0.14em] text-slate-400">
                PRAYAGRAJ / V2.0
              </div>
            </div>
          )}
        </div>

        {/* Navigation Section */}
        <nav className="flex-1 overflow-y-auto px-3 py-5">
          {!collapsed && (
            <div className="mb-2.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
              Operations
            </div>
          )}
          <ul className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.href;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    title={collapsed ? item.label : undefined}
                    className={`group relative flex items-center rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors ${
                      collapsed ? "justify-center" : "gap-2.5"
                    } ${
                      isActive
                        ? "bg-[#162542] text-white"
                        : "text-slate-400 hover:bg-[#111E35] hover:text-slate-200"
                    }`}
                  >
                    {isActive && (
                      <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-[#38BDF8]" />
                    )}
                    <Icon
                      className={`h-4 w-4 shrink-0 ${
                        isActive ? "text-[#60A5FA]" : "text-slate-400 group-hover:text-slate-200"
                      }`}
                      strokeWidth={1.5}
                    />
                    {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                    {!collapsed && item.hasBadge && openIncidentCount > 0 && (
                      <span className="tabular-mono inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-[#DC2626] px-1.5 text-[11px] font-semibold text-white">
                        {openIncidentCount}
                      </span>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        {/* Pinned Bottom System Health Panel */}
        <div className="shrink-0 border-t border-[#1E293B] p-3">
          {!collapsed && (
            <div className="mb-3 rounded-md border border-[#1E293B] bg-[#0F1C33] p-3">
              <div className="mb-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                System Health
              </div>
              <div className="space-y-2 text-[12px]">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">SSE stream</span>
                  <span className="inline-flex items-center gap-1.5 font-medium text-slate-200">
                    <span className={`h-1.5 w-1.5 rounded-full ${statusDot(systemHealth.sseStream)}`} />
                    {systemHealth.sseStream}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">PostGIS</span>
                  <span className="inline-flex items-center gap-1.5 font-medium text-slate-200">
                    <span className={`h-1.5 w-1.5 rounded-full ${statusDot(systemHealth.postgis)}`} />
                    {systemHealth.postgis}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">NetworkX</span>
                  <span className="inline-flex items-center gap-1.5 font-medium text-slate-200">
                    <span className={`h-1.5 w-1.5 rounded-full ${statusDot(systemHealth.networkx)}`} />
                    {systemHealth.networkx}
                  </span>
                </div>
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            className={`flex w-full items-center rounded-md border border-[#1E293B] bg-[#0F1C33] px-2.5 py-2 text-[12px] font-medium text-slate-300 transition-colors hover:bg-[#162542] hover:text-white ${
              collapsed ? "justify-center" : "gap-2"
            }`}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" strokeWidth={1.5} />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" strokeWidth={1.5} />
                <span>Collapse sidebar</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Utility & Evaluator Header */}
        <header className="sticky top-0 z-30 flex h-[60px] shrink-0 items-center justify-between border-b border-[#E2E8F0] bg-[#FFFFFF] px-6">
          <div className="flex items-center gap-2 text-[13px]">
            <span className="text-[#64748B]">Command Center</span>
            <span className="text-[#CBD5E1]">/</span>
            <span className="font-medium text-[#0F172A]">{currentTitle}</span>
            {connectionMode === "SANDBOX" && (
              <span className="ml-2 inline-flex items-center gap-1.5 rounded-full border border-[#FDE68A] bg-[#FFFBEB] px-2.5 py-0.5 text-[11px] font-medium text-[#D97706]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#D97706]" />
                Offline Sandbox
              </span>
            )}
          </div>

          <div className="flex items-center gap-4">
            {/* Live IST Clock */}
            <div className="tabular-mono hidden items-center gap-1.5 text-[12px] text-[#475569] sm:flex">
              <Clock className="h-3.5 w-3.5 text-[#64748B]" strokeWidth={1.5} />
              <span>{istClock}</span>
            </div>

            {/* Evaluator Sandbox Trigger */}
            <div className="relative" ref={popoverRef}>
              <button
                type="button"
                onClick={() => setSandboxOpen((v) => !v)}
                className="inline-flex items-center gap-2 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 text-[12px] font-medium text-[#0F172A] transition-colors hover:bg-[#F1F5F9]"
              >
                <FlaskConical className="h-3.5 w-3.5 text-[#2563EB]" strokeWidth={1.5} />
                <span>
                  <span className="text-[#64748B]">Evaluator Sandbox:</span>{" "}
                  {SCENARIO_META[scenario]?.shortLabel || "Normal Flow"}
                </span>
                <ChevronDown className="h-3.5 w-3.5 text-[#64748B]" strokeWidth={1.5} />
              </button>

              {sandboxOpen && (
                <div className="absolute right-0 mt-2 w-[300px] rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-2 shadow-sm">
                  <div className="px-2.5 py-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                      Choose a Scenario
                    </div>
                    <div className="text-[11px] text-[#64748B]">
                      Dispatches live simulation state across all views.
                    </div>
                  </div>
                  <div className="mt-1 space-y-1">
                    {SCENARIO_LIST.map((id) => {
                      const meta = SCENARIO_META[id];
                      const active = scenario === id;
                      return (
                        <button
                          key={id}
                          type="button"
                          onClick={() => {
                            triggerScenario(id);
                            setSandboxOpen(false);
                          }}
                          className={`flex w-full items-start gap-2.5 rounded-md border px-2.5 py-2 text-left transition-colors ${
                            active
                              ? "border-[#BFDBFE] bg-[#EFF6FF]"
                              : "border-transparent hover:bg-[#F8FAFC]"
                          }`}
                        >
                          <div className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center">
                            {active ? (
                              <Check className="h-3.5 w-3.5 text-[#2563EB]" strokeWidth={2} />
                            ) : (
                              <span className="h-1.5 w-1.5 rounded-full bg-[#CBD5E1]" />
                            )}
                          </div>
                          <div className="min-w-0">
                            <div
                              className={`text-[12px] font-semibold ${
                                active ? "text-[#1D4ED8]" : "text-[#0F172A]"
                              }`}
                            >
                              {meta.label}
                            </div>
                            <div className="text-[11px] leading-snug text-[#64748B]">
                              {meta.description}
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
