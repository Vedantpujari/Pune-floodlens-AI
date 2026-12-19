"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Clock, Info, MapPin } from "lucide-react";
import { fetchHotspotAnalytics, fetchWeeklyAnalytics } from "@/lib/api";
import type { HotspotAnalytics, WeeklyAnalytics } from "@/types/floodlens";

export function AnalyticsPanel() {
  const [weekly, setWeekly] = useState<WeeklyAnalytics | null>(null);
  const [hotspots, setHotspots] = useState<HotspotAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    Promise.all([fetchWeeklyAnalytics(), fetchHotspotAnalytics()])
      .then(([w, h]) => {
        setWeekly(w);
        setHotspots(h);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load analytics."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="p-6 max-w-7xl mx-auto">
        <div className="h-40 rounded-xl bg-white border border-slate-200 animate-pulse" />
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-blue-600" />
          Database-Backed Flood &amp; Civic Operations Analytics
        </h1>
        <p className="text-xs text-slate-600">
          All charts and metrics are aggregated live from PostgreSQL/SQLite records. No
          simulated trends or synthetic numbers are injected.
        </p>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      {/* Turnaround & Inspection Summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4 text-xs">
        <div className="rounded-xl bg-white border border-slate-200 p-4 shadow-xs">
          <div className="text-slate-500 font-medium flex items-center gap-1">
            <Clock className="h-3.5 w-3.5 text-blue-600" /> Avg Verification Time
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1">
            {weekly?.verification_turnaround.avg_minutes !== null &&
            weekly?.verification_turnaround.avg_minutes !== undefined
              ? `${weekly.verification_turnaround.avg_minutes} min`
              : "NO VERIFIED DATA"}
          </div>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-4 shadow-xs">
          <div className="text-slate-500 font-medium">Median Verification Time</div>
          <div className="text-2xl font-bold text-slate-900 mt-1">
            {weekly?.verification_turnaround.median_minutes !== null &&
            weekly?.verification_turnaround.median_minutes !== undefined
              ? `${weekly.verification_turnaround.median_minutes} min`
              : "NO VERIFIED DATA"}
          </div>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-4 shadow-xs">
          <div className="text-slate-500 font-medium">Total Field Inspections</div>
          <div className="text-2xl font-bold text-slate-900 mt-1">
            {weekly?.inspections_summary.total ?? 0}
          </div>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-4 shadow-xs">
          <div className="text-slate-500 font-medium">Completed Inspections</div>
          <div className="text-2xl font-bold text-emerald-700 mt-1">
            {weekly?.inspections_summary.completed ?? 0}
          </div>
        </div>
      </div>

      {/* Charts Row 1: Weekly Incidents & Road Accessibility */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Weekly Incidents &amp; Reports Trend
          </h2>
          {!weekly || weekly.series.length === 0 ? (
            <div className="h-64 rounded-lg border border-dashed border-slate-300 bg-slate-50 flex items-center justify-center text-xs text-slate-500">
              0 incidents/reports in database for weekly aggregation.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={weekly.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="reports" name="Reports" fill="#0284c7" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="incidents" name="Incidents" fill="#d97706" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="verified" name="Verified" fill="#dc2626" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Wakad Road Accessibility Status Distribution
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hotspots?.road_accessibility_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Road Segments" fill="#0f172a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2: Asset Exposure & Repeated Hotspots */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Critical Asset Exposure Breakdown
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hotspots?.asset_exposure_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="status" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Public Facilities" fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
            <MapPin className="h-4 w-4 text-rose-600" />
            Repeated Waterlogging Locations (Wakad Roads)
          </h2>
          {!hotspots || hotspots.hotspots.length === 0 ? (
            <div className="h-64 rounded-lg border border-dashed border-slate-300 bg-slate-50 flex items-center justify-center text-xs text-slate-500">
              No repeated waterlogging locations recorded in database yet.
            </div>
          ) : (
            <div className="overflow-x-auto max-h-64 overflow-y-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Road / Location</th>
                    <th className="px-3 py-2">Incidents</th>
                    <th className="px-3 py-2">Reports</th>
                    <th className="px-3 py-2">Verified</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {hotspots.hotspots.map((h, idx) => (
                    <tr key={`${h.location}-${idx}`}>
                      <td className="px-3 py-2 font-medium text-slate-900">{h.location}</td>
                      <td className="px-3 py-2 font-mono">{h.incident_count}</td>
                      <td className="px-3 py-2 font-mono">{h.report_count}</td>
                      <td className="px-3 py-2 font-mono">{h.verified_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 flex items-start gap-2.5 text-xs text-slate-600">
        <Info className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
        <div>
          <strong>Ward / Sub-Locality Boundaries:</strong>{" "}
          {hotspots?.subward_boundary_status || "DATA UNAVAILABLE"}
        </div>
      </div>
    </div>
  );
}
