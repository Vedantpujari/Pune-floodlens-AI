"use client";

import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Compass,
  Cpu,
  Landmark,
  Map,
  Route,
  Shield,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import type { NavSectionId } from "@/components/Sidebar";

interface WelcomeGuideModalProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (section: NavSectionId) => void;
  onOpenReportModal: () => void;
}

type GuideTab = "tour" | "impact" | "roles";

const TOUR_STEPS: {
  section: NavSectionId;
  title: string;
  badge: string;
  desc: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  {
    section: "map",
    title: "1. Explore Live Wakad Risk Map",
    badge: "2,461 OSM Roads",
    desc: "Zoom real Wakad streets, toggle hospitals & schools, inspect incident badges, and click any road to report waterlogging.",
    icon: Map,
  },
  {
    section: "routes",
    title: "2. Test Hazard-Aware Route Detours",
    badge: "NetworkX Graph",
    desc: "Compare the shortest path against a hazard-aware detour that avoids confirmed CLOSED/RESTRICTED segments.",
    icon: Route,
  },
  {
    section: "ai",
    title: "3. Try AI Triage & Duplicate Detection",
    badge: "5-Signal Match",
    desc: "Upload or select a report photo to run waterlogging classification and rank possible duplicate citizen reports.",
    icon: Cpu,
  },
  {
    section: "assets",
    title: "4. Check Critical Facility Exposure",
    badge: "86 Civic Assets",
    desc: "See which hospitals, clinics, schools, and civic sites are physically affected or have road access at risk.",
    icon: Building2,
  },
  {
    section: "inspections",
    title: "5. Field Inspections & Analytics",
    badge: "RBAC Workflow",
    desc: "Track inspector dispatch tasks, turnaround trends, hotspots, and immutable audit logs.",
    icon: ClipboardCheck,
  },
];

export function WelcomeGuideModal({
  open,
  onClose,
  onNavigate,
  onOpenReportModal,
}: WelcomeGuideModalProps) {
  const [tab, setTab] = useState<GuideTab>("tour");

  if (!open) return null;

  const jumpTo = (section: NavSectionId) => {
    onNavigate(section);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/45 backdrop-blur-[1px] p-4">
      <div className="w-full max-w-2xl rounded-2xl bg-white shadow-xl border border-neutral-200 overflow-hidden">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-neutral-200 bg-white px-6 py-5">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-xs">
              <Compass className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-bold text-black">
                Welcome to Pune FloodLens AI
              </h2>
              <p className="text-xs text-neutral-500 mt-0.5">
                Quick guide for new visitors, reviewers, and civic-tech evaluators · Wakad, PCMC
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100 hover:text-black"
            aria-label="Close guide"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 border-b border-neutral-200 bg-neutral-50 px-6 py-2.5 text-xs font-semibold">
          {[
            { id: "tour" as const, label: "Quick Tour", icon: Sparkles },
            { id: "impact" as const, label: "Problem & Gov Impact", icon: Landmark },
            { id: "roles" as const, label: "Demo Roles", icon: Users },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition-colors ${
                  active
                    ? "bg-white text-blue-700 border border-neutral-200 shadow-xs"
                    : "text-neutral-600 hover:text-black border border-transparent"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
        </div>

        {/* Body */}
        <div className="p-6 max-h-[65vh] overflow-y-auto space-y-4">
          {tab === "tour" && (
            <>
              <p className="text-xs text-neutral-600 leading-relaxed">
                This platform combines real <strong>OpenStreetMap Wakad</strong> roads and civic
                assets with citizen waterlogging reports, AI triage, and road-network routing.
                Simulated records are always labeled{" "}
                <span className="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-bold text-purple-800">
                  DEMO DATA
                </span>{" "}
                so missing data is never presented as safe.
              </p>

              <div className="space-y-2.5">
                {TOUR_STEPS.map((step) => {
                  const Icon = step.icon;
                  return (
                    <button
                      key={step.section}
                      type="button"
                      onClick={() => jumpTo(step.section)}
                      className="w-full flex items-center justify-between gap-3 rounded-xl border border-neutral-200 bg-white p-3.5 text-left hover:border-blue-300 hover:bg-blue-50/40 transition-colors group"
                    >
                      <div className="flex items-start gap-3 min-w-0">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-50 border border-blue-200 text-blue-600">
                          <Icon className="h-4 w-4" />
                        </span>
                        <div className="min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-xs font-bold text-black">{step.title}</span>
                            <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-[10px] font-semibold text-neutral-600">
                              {step.badge}
                            </span>
                          </div>
                          <p className="text-[11px] text-neutral-500 mt-0.5">{step.desc}</p>
                        </div>
                      </div>
                      <ArrowRight className="h-4 w-4 shrink-0 text-neutral-400 group-hover:text-blue-600 transition-colors" />
                    </button>
                  );
                })}
              </div>
            </>
          )}

          {tab === "impact" && (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-4 space-y-2">
                  <div className="flex items-center gap-1.5 font-bold text-rose-900">
                    <AlertTriangle className="h-4 w-4 text-rose-600" />
                    The Civic Problem
                  </div>
                  <ul className="space-y-1.5 text-rose-900/90 list-disc pl-4 leading-relaxed">
                    <li>Monsoon waterlogging reports arrive scattered across calls and social media.</li>
                    <li>Duplicate reports waste inspection capacity during peak rainfall.</li>
                    <li>Officials lack street-level visibility into blocked hospital &amp; school access.</li>
                    <li>Unverified rumors can be mistaken for safe or closed routes.</li>
                  </ul>
                </div>

                <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-4 space-y-2">
                  <div className="flex items-center gap-1.5 font-bold text-blue-950">
                    <CheckCircle2 className="h-4 w-4 text-blue-600" />
                    How FloodLens AI Helps PCMC
                  </div>
                  <ul className="space-y-1.5 text-blue-950/90 list-disc pl-4 leading-relaxed">
                    <li>Centralizes geo-tagged reports snapped to real Wakad OSM road segments.</li>
                    <li>Strips EXIF/GPS metadata automatically to protect citizen privacy.</li>
                    <li>Ranks likely duplicates and prioritizes field inspection dispatch.</li>
                    <li>Computes hazard-aware detours &amp; logs every verification in an audit trail.</li>
                  </ul>
                </div>
              </div>

              <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-4 text-[11px] text-neutral-600 leading-relaxed">
                <strong className="text-black">Important Disclaimer:</strong> FloodLens AI is a
                decision-support prototype complementing PCMC and IMD workflows. It does{" "}
                <strong>not</strong> replace official emergency warnings or guarantee route safety
                when live rainfall or elevation feeds are marked <code>DATA UNAVAILABLE</code>.
              </div>
            </div>
          )}

          {tab === "roles" && (
            <div className="space-y-3 text-xs">
              <p className="text-neutral-600 leading-relaxed">
                Authentication uses <strong>Argon2id + JWT RBAC</strong>. Run{" "}
                <code className="rounded bg-neutral-100 px-1.5 py-0.5 font-mono text-[11px] text-black">
                  python scripts/seed_demo_scenario.py
                </code>{" "}
                from <code className="rounded bg-neutral-100 px-1.5 py-0.5 font-mono text-[11px] text-black">backend/</code>{" "}
                to populate local review accounts and clearly-labeled <code>[DEMO DATA]</code> records.
              </p>

              <div className="grid grid-cols-1 gap-2.5">
                {[
                  {
                    role: "CITIZEN",
                    perms: "Browse map, submit waterlogging reports with photo (EXIF stripped), track report codes.",
                    tone: "border-neutral-200 bg-neutral-50",
                  },
                  {
                    role: "FIELD_WORKER",
                    perms: "All citizen features + verify incidents, update road status (OPEN/CAUTION/CLOSED), complete inspections.",
                    tone: "border-blue-200 bg-blue-50/50",
                  },
                  {
                    role: "ADMIN",
                    perms: "Full command access + assign inspections, run risk/exposure engines, manage roles, view audit logs.",
                    tone: "border-neutral-900 bg-white",
                  },
                ].map((r) => (
                  <div key={r.role} className={`rounded-xl border p-3.5 ${r.tone}`}>
                    <div className="flex items-center gap-2">
                      <Shield className="h-3.5 w-3.5 text-blue-600" />
                      <span className="font-mono font-bold text-black">{r.role}</span>
                    </div>
                    <p className="text-[11px] text-neutral-600 mt-1">{r.perms}</p>
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-neutral-500">
                Local dev accounts are documented in <code>scripts/seed_dev_users.py</code>. Always
                change passwords or disable seed accounts before any public deployment.
              </p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-neutral-200 bg-neutral-50 px-6 py-3.5">
          <button
            type="button"
            onClick={() => {
              onClose();
              onOpenReportModal();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-300 bg-white px-3.5 py-2 text-xs font-semibold text-black hover:bg-neutral-100"
          >
            Submit Sample Report
          </button>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              Got It, Explore App
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
