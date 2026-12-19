"use client";

import { useMemo, useState } from "react";
import { ImageIcon, Search, ShieldCheck } from "lucide-react";
import { resolveMediaUrl } from "@/lib/api";
import type { Incident, Report, User } from "@/types/floodlens";

export function ReportsTable({
  reports,
  currentUser,
  onOpenReportModal,
}: {
  reports: Report[];
  currentUser: User | null;
  onOpenReportModal: () => void;
}) {
  const [trackingQuery, setTrackingQuery] = useState("");
  const [onlyMine, setOnlyMine] = useState(false);

  const visibleReports = useMemo(() => {
    return reports.filter((r) => {
      if (onlyMine && currentUser && r.user_id !== currentUser.id) return false;
      if (
        trackingQuery.trim() &&
        !r.tracking_code.toLowerCase().includes(trackingQuery.trim().toLowerCase())
      ) {
        return false;
      }
      return true;
    });
  }, [reports, onlyMine, currentUser, trackingQuery]);

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Citizen Waterlogging Reports</h1>
          <p className="text-xs text-slate-500">
            Database-backed observation log with tracking IDs, sanitized photo evidence, and snapped roads.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenReportModal}
          className="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-blue-700 self-start"
        >
          New Report
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center rounded-lg bg-white border border-slate-300 px-3 py-1.5 w-64">
          <Search className="h-3.5 w-3.5 text-slate-400 mr-2" />
          <input
            type="text"
            value={trackingQuery}
            onChange={(e) => setTrackingQuery(e.target.value)}
            placeholder="Track by ID (FL-WKD-...)"
            className="w-full text-xs text-slate-900 focus:outline-none"
          />
        </div>

        {currentUser && (
          <label className="flex items-center gap-2 rounded-lg bg-white border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={onlyMine}
              onChange={(e) => setOnlyMine(e.target.checked)}
            />
            <span>My Submitted Reports Only</span>
          </label>
        )}
      </div>

      {visibleReports.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No matching reports found. Use &ldquo;New Report&rdquo; or click on the Live Risk Map to
          submit a waterlogging observation.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Tracking ID</th>
                <th className="px-4 py-3">Title &amp; Notes</th>
                <th className="px-4 py-3">Photo</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Observed At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visibleReports.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-700">
                    {r.tracking_code}
                    {r.is_demo && (
                      <span className="ml-2 rounded bg-purple-100 px-1.5 py-0.5 text-[10px] text-purple-800">
                        DEMO DATA
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-slate-900 font-medium">{r.title}</div>
                    {r.description && (
                      <div className="text-xs text-slate-500 line-clamp-1">{r.description}</div>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {r.media_items && r.media_items.length > 0 ? (
                      <a
                        href={resolveMediaUrl(r.media_items[0].url)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700 hover:underline"
                      >
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={resolveMediaUrl(r.media_items[0].url)}
                          alt={r.title}
                          className="h-9 w-12 rounded object-cover border border-slate-200"
                        />
                      </a>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                        <ImageIcon className="h-3.5 w-3.5" /> None
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-slate-700">
                    {r.reported_severity}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                        r.verification_status === "VERIFIED"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {r.verification_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {new Date(r.observed_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function IncidentsTable({
  incidents,
  canVerify,
  onSelectVerify,
}: {
  incidents: Incident[];
  canVerify: boolean;
  onSelectVerify: (incident: Incident) => void;
}) {
  return (
    <div className="p-6 max-w-7xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Tracked Waterlogging Incidents</h1>
          <p className="text-xs text-slate-500">
            Aggregated incidents snapped to OpenStreetMap Wakad road segments.
          </p>
        </div>
        {!canVerify && (
          <span className="text-xs text-slate-500">
            Sign in as Field Worker or Admin to verify incidents.
          </span>
        )}
      </div>

      {incidents.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No incidents recorded in database yet.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Location / Title</th>
                <th className="px-4 py-3">Snapped Road</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Verification</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Reports</th>
                <th className="px-4 py-3">Last Observed</th>
                {canVerify && <th className="px-4 py-3 text-right">Action</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {incidents.map((inc) => (
                <tr key={inc.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-700">
                    {inc.incident_code}
                    {inc.is_demo && (
                      <span className="ml-2 rounded bg-purple-100 px-1.5 py-0.5 text-[10px] text-purple-800">
                        DEMO DATA
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-900 font-medium">{inc.title}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {inc.road_name || "Unnamed / Unsnapped"}
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-slate-700">{inc.severity}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                        inc.verification_status === "VERIFIED"
                          ? "bg-rose-100 text-rose-800"
                          : inc.verification_status === "RESOLVED"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {inc.verification_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-slate-700">
                    {inc.priority_level}
                  </td>
                  <td className="px-4 py-3 text-xs font-mono text-slate-700">
                    {inc.report_count}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {new Date(inc.last_observed_at).toLocaleString()}
                  </td>
                  {canVerify && (
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectVerify(inc)}
                        className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                      >
                        <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                        Verify
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
