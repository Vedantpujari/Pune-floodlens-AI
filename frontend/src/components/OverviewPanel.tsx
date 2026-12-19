"use client";

import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CloudOff,
  Compass,
  Cpu,
  Database,
  FileText,
  MapPin,
  Route,
  RouteOff,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type { NavSectionId } from "@/components/Sidebar";
import type { HealthResponse, Incident, OverviewStats } from "@/types/floodlens";

interface OverviewPanelProps {
  stats: OverviewStats | null;
  health: HealthResponse | null;
  incidents: Incident[];
  loading: boolean;
  onOpenMap: () => void;
  onOpenReportModal: () => void;
  onOpenGuide: () => void;
  onNavigate: (section: NavSectionId) => void;
}

export function OverviewPanel({
  stats,
  health,
  incidents,
  loading,
  onOpenMap,
  onOpenReportModal,
  onOpenGuide,
  onNavigate,
}: OverviewPanelProps) {
  if (loading && !stats) {
    return (
      <div className="p-6 space-y-4">
        <div className="h-24 rounded-xl bg-white border border-slate-200 animate-pulse" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  const cards = [
    {
      label: "Total Submitted Reports",
      value: stats?.total_reports ?? 0,
      sub: "Database-backed observations",
      icon: FileText,
      tone: "text-blue-700 bg-blue-50 border-blue-200",
    },
    {
      label: "Verified Incidents",
      value: stats?.verified_incidents ?? 0,
      sub: "Field / official confirmation",
      icon: ShieldCheck,
      tone: "text-emerald-700 bg-emerald-50 border-emerald-200",
    },
    {
      label: "Pending Verification",
      value: stats?.pending_verification ?? 0,
      sub: "Awaiting inspector review",
      icon: ShieldAlert,
      tone: "text-amber-700 bg-amber-50 border-amber-200",
    },
    {
      label: "High-Priority Incidents",
      value: stats?.high_priority_incidents ?? 0,
      sub: "Severe or escalated",
      icon: AlertTriangle,
      tone: "text-rose-700 bg-rose-50 border-rose-200",
    },
    {
      label: "Confirmed Road Restrictions",
      value: stats?.restricted_roads ?? 0,
      sub: `Out of ${stats?.total_road_segments ?? 0} OSM segments`,
      icon: RouteOff,
      tone: "text-slate-700 bg-slate-100 border-slate-200",
    },
    {
      label: "Mapped Public Facilities",
      value: stats?.total_assets ?? 0,
      sub: "OpenStreetMap Wakad assets",
      icon: Building2,
      tone: "text-indigo-700 bg-indigo-50 border-indigo-200",
    },
  ];

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      <div className="flex flex-col gap-4 rounded-xl bg-white border border-neutral-200 border-t-4 border-t-blue-600 p-6 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-600">
            Municipal Decision Support · Wakad, Pimpri-Chinchwad
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-black">
            From Flood Intelligence to Faster Civic Action.
          </h1>
          <p className="mt-1.5 text-sm text-neutral-600 max-w-2xl">
            Every metric below is queried live from the backend database. No simulated counts or
            fabricated weather figures are displayed.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5 shrink-0">
          <button
            type="button"
            onClick={onOpenMap}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 transition-colors shadow-xs"
          >
            <MapPin className="h-4 w-4" />
            Open Live Wakad Map
          </button>
          <button
            type="button"
            onClick={onOpenReportModal}
            className="inline-flex items-center gap-2 rounded-lg bg-black px-4 py-2.5 text-sm font-semibold text-white hover:bg-neutral-800 transition-colors shadow-xs"
          >
            Report Waterlogging
          </button>
        </div>
      </div>

      {/* First-Time Visitor Quick Start */}
      <div className="rounded-xl bg-white border border-neutral-200 p-4 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2 text-xs font-bold text-black">
            <Compass className="h-4 w-4 text-blue-600" />
            <span>New here? Start exploring in 30 seconds</span>
          </div>
          <button
            type="button"
            onClick={onOpenGuide}
            className="text-xs font-semibold text-blue-600 hover:text-blue-800 inline-flex items-center gap-1"
          >
            Open Full Guide <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
          <button
            type="button"
            onClick={onOpenMap}
            className="flex items-center justify-between rounded-lg border border-neutral-200 bg-neutral-50/70 px-3.5 py-2.5 text-left hover:border-blue-300 hover:bg-blue-50/50 transition-colors"
          >
            <div>
              <div className="text-xs font-semibold text-black flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5 text-blue-600" /> Live Wakad GIS
              </div>
              <div className="text-[11px] text-neutral-500">Click roads &amp; incidents</div>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-neutral-400" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate("routes")}
            className="flex items-center justify-between rounded-lg border border-neutral-200 bg-neutral-50/70 px-3.5 py-2.5 text-left hover:border-blue-300 hover:bg-blue-50/50 transition-colors"
          >
            <div>
              <div className="text-xs font-semibold text-black flex items-center gap-1.5">
                <Route className="h-3.5 w-3.5 text-blue-600" /> Route Detour Demo
              </div>
              <div className="text-[11px] text-neutral-500">Avoid flooded closures</div>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-neutral-400" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate("ai")}
            className="flex items-center justify-between rounded-lg border border-neutral-200 bg-neutral-50/70 px-3.5 py-2.5 text-left hover:border-blue-300 hover:bg-blue-50/50 transition-colors"
          >
            <div>
              <div className="text-xs font-semibold text-black flex items-center gap-1.5">
                <Cpu className="h-3.5 w-3.5 text-blue-600" /> AI &amp; Duplicate Check
              </div>
              <div className="text-[11px] text-neutral-500">Triage &amp; 5-signal match</div>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-neutral-400" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl bg-white p-5 border border-slate-200 shadow-xs flex items-start justify-between"
            >
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  {card.label}
                </p>
                <p className="mt-2 text-3xl font-bold text-slate-900 tabular-nums">
                  {card.value}
                </p>
                <p className="mt-1 text-xs text-slate-500">{card.sub}</p>
              </div>
              <div className={`rounded-lg border p-2.5 ${card.tone}`}>
                <Icon className="h-5 w-5" />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Database className="h-4 w-4 text-blue-600" />
              Live Data Sources &amp; Attribution
            </h2>
            {health && (
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                DB: {health.database.dialect.toUpperCase()}
                {health.database.postgis_mode ? " + PostGIS" : " (Local Dev)"}
              </span>
            )}
          </div>

          <div className="divide-y divide-slate-100">
            {(stats?.data_sources || []).map((src) => (
              <div key={src.name} className="py-3 flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium text-slate-800">{src.name}</p>
                  <p className="text-xs text-slate-500">
                    {src.last_updated
                      ? `Last updated: ${new Date(src.last_updated).toLocaleString()}`
                      : "Timestamp: Not yet connected"}
                  </p>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    src.status === "CONNECTED"
                      ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                      : "bg-slate-100 text-slate-600 border border-slate-200"
                  }`}
                >
                  {src.status}
                </span>
              </div>
            ))}
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 flex items-start gap-2.5 text-xs text-slate-600">
            <CloudOff className="h-4 w-4 text-slate-500 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-slate-800">Rainfall Telemetry: </span>
              {stats?.rainfall_status || "DATA UNAVAILABLE"}
            </div>
          </div>
        </div>

        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">
              Recent Incident Activity
            </h2>
            <span className="text-xs text-slate-500">
              {incidents.length} tracked in DB
            </span>
          </div>

          {incidents.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center space-y-2">
              <p className="text-sm font-medium text-slate-700">
                No waterlogging incidents recorded in database yet.
              </p>
              <p className="text-xs text-slate-500">
                Submit a real field observation on the Live Risk Map to test the end-to-end
                incident pipeline.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
              {incidents.slice(0, 6).map((inc) => (
                <div key={inc.id} className="py-3 flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-mono font-semibold text-slate-500">
                        {inc.incident_code}
                      </span>
                      <span className="text-sm font-medium text-slate-900">{inc.title}</span>
                      {inc.is_demo && (
                        <span className="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-bold text-purple-800">
                          DEMO DATA
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {inc.road_name ? `Nearest road: ${inc.road_name} · ` : ""}
                      Observed: {new Date(inc.last_observed_at).toLocaleString()}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                      inc.verification_status === "VERIFIED"
                        ? "bg-rose-100 text-rose-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {inc.verification_status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
