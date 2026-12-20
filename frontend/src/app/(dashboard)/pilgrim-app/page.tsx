"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeft, PhoneCall, Plus, QrCode, ShieldCheck } from "lucide-react";
import { MiniSafeGhatMap } from "@/components/map/MiniSafeGhatMap";
import { EmergencyHelpModal } from "@/components/drawers/EmergencyHelpModal";

const COPY = {
  EN: {
    subtitle: "PILGRIM COMPANION",
    heroTitle: "Find a safer ghat",
    heroSub: "Lower crowd density near your location.",
    nearestLabel: "NEAREST SAFE GHAT",
    ghatName: "Arail Ghat",
    badge: "Low crowd",
    walk: "WALK",
    walkVal: "12 min",
    wait: "WAIT",
    waitVal: "5–10 min",
    density: "DENSITY",
    directionsTitle: "Walking directions (0.9 km)",
    steps: [
      { title: "Follow the riverside path", dist: "320 m" },
      { title: "Turn right at the blue marker", dist: "240 m" },
      { title: "Continue to Arail Ghat", dist: "340 m" },
    ],
    sos: "SOS",
    medical: "Medical help",
    mapLabel: "ARAIL GHAT",
  },
  HI: {
    subtitle: "तीर्थयात्री सहायक",
    heroTitle: "सुरक्षित घाट खोजें",
    heroSub: "आपके स्थान के पास कम भीड़ वाला घाट।",
    nearestLabel: "निकटतम सुरक्षित घाट",
    ghatName: "अरैल घाट",
    badge: "कम भीड़",
    walk: "पैदल",
    walkVal: "12 मिनट",
    wait: "प्रतीक्षा",
    waitVal: "5–10 मि",
    density: "घनत्व",
    directionsTitle: "पैदल मार्ग निर्देश (0.9 किमी)",
    steps: [
      { title: "नदी किनारे के रास्ते पर चलें", dist: "320 मी" },
      { title: "नीले चिह्न पर दाएँ मुड़ें", dist: "240 मी" },
      { title: "अरैल घाट तक आगे बढ़ें", dist: "340 मी" },
    ],
    sos: "SOS",
    medical: "चिकित्सा सहायता",
    mapLabel: "अरैल घाट",
  },
};

export default function PilgrimAppPage() {
  const [lang, setLang] = useState<"EN" | "HI">("EN");
  const [helpOpen, setHelpOpen] = useState(false);
  const [helpType, setHelpType] = useState<"SOS" | "MEDICAL">("SOS");
  const [dispatched, setDispatched] = useState(false);

  const t = COPY[lang];

  return (
    <div className="mx-auto flex max-w-[1060px] flex-col items-center justify-center gap-8 py-2 lg:flex-row lg:items-start">
      {/* Centered 390px Mobile Device Viewport Frame */}
      <div className="w-[390px] max-w-full overflow-hidden rounded-[26px] border border-[#CBD5E1] bg-[#F8FAFC] shadow-sm">
        {/* Mobile Top Bar */}
        <div className="flex items-center justify-between bg-[#0B1526] px-4 py-3.5 text-white">
          <div className="flex items-center gap-2.5">
            <Link
              href="/overview"
              className="rounded-md p-1 text-slate-300 hover:bg-[#162542] hover:text-white"
              aria-label="Back to command center"
            >
              <ArrowLeft className="h-4 w-4" strokeWidth={1.75} />
            </Link>
            <div>
              <div className="text-[13px] font-semibold leading-tight">KumbhFlow AI</div>
              <div className="tabular-mono text-[9px] tracking-[0.14em] text-slate-400">
                {t.subtitle}
              </div>
            </div>
          </div>

          <div className="inline-flex rounded-md border border-[#1E293B] bg-[#111E35] p-0.5 text-[11px] font-semibold">
            {(["EN", "HI"] as const).map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => setLang(code)}
                className={`rounded px-2 py-0.5 transition-colors ${
                  lang === code ? "bg-[#2563EB] text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                {code}
              </button>
            ))}
          </div>
        </div>

        {/* Mobile Body */}
        <div className="space-y-4 p-4">
          {/* Hero Heading */}
          <div>
            <h1 className="text-[20px] font-semibold tracking-tight text-[#0F172A]">
              {t.heroTitle}
            </h1>
            <p className="mt-0.5 text-[12px] text-[#64748B]">{t.heroSub}</p>
          </div>

          {/* Nearest Safe Ghat Card */}
          <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]">
                  {t.nearestLabel}
                </div>
                <div className="mt-0.5 text-[17px] font-semibold text-[#0F172A]">
                  {t.ghatName}
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-semibold text-[#059669]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#059669]" />
                {t.badge}
              </span>
            </div>

            <div className="tabular-mono my-3.5 grid grid-cols-3 gap-2 border-y border-[#E2E8F0] py-2.5 text-center">
              <div>
                <div className="text-[9px] font-semibold uppercase text-[#64748B]">{t.walk}</div>
                <div className="mt-0.5 text-[13px] font-semibold text-[#0F172A]">{t.walkVal}</div>
              </div>
              <div>
                <div className="text-[9px] font-semibold uppercase text-[#64748B]">{t.wait}</div>
                <div className="mt-0.5 text-[13px] font-semibold text-[#0F172A]">{t.waitVal}</div>
              </div>
              <div>
                <div className="text-[9px] font-semibold uppercase text-[#64748B]">{t.density}</div>
                <div className="mt-0.5 text-[13px] font-semibold text-[#059669]">1.24 p/m²</div>
              </div>
            </div>

            <MiniSafeGhatMap destinationLabel={t.mapLabel} />

            {/* Walking Directions */}
            <div className="mt-4 space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#475569]">
                {t.directionsTitle}
              </div>
              {t.steps.map((st, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between gap-2 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-[12px]"
                >
                  <div className="flex items-center gap-2.5">
                    <span className="tabular-mono flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-[#BFDBFE] bg-[#EFF6FF] text-[10px] font-semibold text-[#2563EB]">
                      {idx + 1}
                    </span>
                    <span className="font-medium text-[#0F172A]">{st.title}</span>
                  </div>
                  <span className="tabular-mono shrink-0 text-[11px] text-[#64748B]">
                    {st.dist}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Bottom Emergency Bar */}
          <div className="grid grid-cols-2 gap-2.5 pt-1">
            <button
              type="button"
              onClick={() => {
                setHelpType("SOS");
                setDispatched(false);
                setHelpOpen(true);
              }}
              className="inline-flex items-center justify-center gap-2 rounded-md bg-[#DC2626] py-2.5 text-[13px] font-semibold text-white transition-colors hover:bg-[#B91C1C]"
            >
              <PhoneCall className="h-4 w-4" strokeWidth={1.75} />
              <span>{t.sos}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setHelpType("MEDICAL");
                setDispatched(false);
                setHelpOpen(true);
              }}
              className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[#BFDBFE] bg-[#EFF6FF] py-2.5 text-[13px] font-semibold text-[#2563EB] transition-colors hover:bg-[#DBEAFE]"
            >
              <Plus className="h-4 w-4" strokeWidth={2} />
              <span>{t.medical}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Optional Side Note */}
      <aside className="max-w-[300px] space-y-4">
        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-[#0F172A]">
            <QrCode className="h-4 w-4 text-[#2563EB]" strokeWidth={1.5} />
            <span>Zero-install web access</span>
          </div>
          <p className="mt-2 text-[12px] leading-relaxed text-[#64748B]">
            Pilgrims scan sector signage QR codes to open this lightweight companion directly
            in any mobile browser — no app store download required.
          </p>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] p-4">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-[#0F172A]">
            <ShieldCheck className="h-4 w-4 text-[#059669]" strokeWidth={1.5} />
            <span>Degraded-network safe</span>
          </div>
          <p className="mt-2 text-[12px] leading-relaxed text-[#64748B]">
            If live telemetry drops during peak cell congestion, the companion preserves the
            last verified safe ghat, bilingual directions, and 1920/112 emergency contacts.
          </p>
        </div>
      </aside>

      <EmergencyHelpModal
        open={helpOpen}
        lang={lang}
        type={helpType}
        dispatched={dispatched}
        onClose={() => setHelpOpen(false)}
        onDispatch={() => setDispatched(true)}
      />
    </div>
  );
}
