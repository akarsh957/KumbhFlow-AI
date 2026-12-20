"use client";

import React from "react";
import { X, PhoneCall, MapPin, CheckCircle2 } from "lucide-react";

interface EmergencyHelpModalProps {
  open: boolean;
  lang: "EN" | "HI";
  type: "SOS" | "MEDICAL";
  dispatched: boolean;
  onClose: () => void;
  onDispatch: () => void;
}

export function EmergencyHelpModal({
  open,
  lang,
  type,
  dispatched,
  onClose,
  onDispatch,
}: EmergencyHelpModalProps) {
  if (!open) return null;

  const isHi = lang === "HI";
  const title = isHi ? "आपातकालीन सहायता प्राप्त करें" : "Get emergency help";
  const subtitle = isHi
    ? "निकटतम मेला मार्शल को सूचित करें या नजदीकी मेडिकल ट्राइएज केंद्र पर जाएँ।"
    : "Alert the nearest event marshal or go to a staffed Medical Triage point.";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0B1526]/45 p-4">
      <div className="w-full max-w-[356px] rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] shadow-sm">
        <div className="flex items-start justify-between border-b border-[#E2E8F0] px-4 py-3.5">
          <div>
            <h3 className="text-[15px] font-semibold text-[#0F172A]">{title}</h3>
            <p className="mt-1 text-[12px] leading-snug text-[#64748B]">{subtitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-[#64748B] hover:bg-[#F1F5F9]"
            aria-label="Close emergency dialog"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div className="space-y-3 p-4">
          <div className="flex items-center gap-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-[#EFF6FF] text-[#2563EB]">
              <MapPin className="h-4 w-4" strokeWidth={1.5} />
            </div>
            <div className="min-w-0">
              <div className="text-[12px] font-semibold text-[#0F172A]">
                {isHi ? "मेडिकल ट्राइएज — सेक्टर 4" : "Medical Triage — Sector 4"}
              </div>
              <div className="tabular-mono text-[11px] text-[#64748B]">
                {isHi ? "380 मी • 5 मिनट पैदल" : "380 m away • 5 min walk"}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3 rounded-md border border-[#FECACA] bg-[#FEF2F2] p-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-white text-[#DC2626]">
              <PhoneCall className="h-4 w-4" strokeWidth={1.5} />
            </div>
            <div>
              <div className="text-[12px] font-semibold text-[#991B1B]">
                {isHi ? "हेल्पलाइन 1920 / पुलिस 112" : "Mela Helpline 1920 / Police 112"}
              </div>
              <div className="text-[11px] text-[#DC2626]">
                {isHi ? "24×7 बहुभाषी आपातकालीन डेस्क" : "24×7 multilingual emergency desk"}
              </div>
            </div>
          </div>

          {dispatched && (
            <div className="flex items-center gap-2 rounded-md border border-[#A7F3D0] bg-[#ECFDF5] p-2.5 text-[12px] font-medium text-[#059669]">
              <CheckCircle2 className="h-4 w-4 shrink-0" strokeWidth={1.75} />
              <span>
                {isHi
                  ? "सहायता अनुरोध निकटतम मार्शल को भेजा गया।"
                  : `${type === "SOS" ? "SOS" : "Medical"} alert logged for nearest marshal.`}
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 border-t border-[#E2E8F0] bg-[#F8FAFC] p-3">
          <button
            type="button"
            onClick={onClose}
            className="flex-1 rounded-md border border-[#E2E8F0] bg-white py-2 text-[12px] font-medium text-[#475569]"
          >
            {isHi ? "बंद करें" : "Close"}
          </button>
          {!dispatched && (
            <button
              type="button"
              onClick={onDispatch}
              className="flex-1 rounded-md bg-[#DC2626] py-2 text-[12px] font-semibold text-white hover:bg-[#B91C1C]"
            >
              {isHi ? "मार्शल को अलर्ट करें" : "Alert Event Marshal"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
