"use client";

import React from "react";
import { X, Radio, CheckCircle2 } from "lucide-react";

interface BroadcastModalProps {
  open: boolean;
  origin: string;
  destination: string;
  sent: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export function BroadcastModal({
  open,
  origin,
  destination,
  sent,
  onClose,
  onConfirm,
}: BroadcastModalProps) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0B1526]/40 p-4">
      <div className="w-full max-w-[480px] rounded-lg border border-[#E2E8F0] bg-[#FFFFFF] shadow-sm">
        <div className="flex items-start justify-between border-b border-[#E2E8F0] px-5 py-4">
          <div>
            <div className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748B]">
              Dynamic Routing / Signage Control
            </div>
            <h3 className="mt-1 text-[16px] font-semibold text-[#0F172A]">
              Review Broadcast
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-[#64748B] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div className="rounded-md border border-[#1E293B] bg-[#0B1526] p-4">
            <div className="tabular-mono flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <Radio className="h-3 w-3 text-[#38BDF8]" strokeWidth={1.5} />
                6 Boards / {origin.toUpperCase()} → {destination.toUpperCase()}
              </span>
              <span className="text-[#10B981]">LED PREVIEW</span>
            </div>
            <p className="tabular-mono mt-3 text-[15px] font-medium leading-relaxed text-[#FDE68A]">
              &ldquo;For {destination}, follow signs via Parade Ground.&rdquo;
            </p>
          </div>

          {sent ? (
            <div className="flex items-center gap-2 rounded-md border border-[#A7F3D0] bg-[#ECFDF5] px-3.5 py-2.5 text-[13px] font-medium text-[#059669]">
              <CheckCircle2 className="h-4 w-4 shrink-0" strokeWidth={1.75} />
              <span>Simulated broadcast dispatched to 6 connected signage boards.</span>
            </div>
          ) : (
            <p className="text-[12px] leading-relaxed text-[#64748B]">
              This message updates digital direction boards at Prayagraj Jn, Parade Ground,
              Kali Sadak Chowk, Triveni Marg, and Pontoon Bridge 2 approaches.
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-[#E2E8F0] bg-[#F8FAFC] px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-[#E2E8F0] bg-[#FFFFFF] px-3.5 py-1.5 text-[13px] font-medium text-[#475569] hover:bg-[#F1F5F9]"
          >
            {sent ? "Close" : "Cancel"}
          </button>
          {!sent && (
            <button
              type="button"
              onClick={onConfirm}
              className="rounded-md bg-[#2563EB] px-3.5 py-1.5 text-[13px] font-medium text-white hover:bg-[#1D4ED8]"
            >
              Simulate broadcast
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
