"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Building2,
  Loader2,
  RefreshCw,
  ShieldQuestion,
} from "lucide-react";
import {
  fetchAssetExposures,
  fetchRiskPriorityList,
  runRiskAssessment,
} from "@/lib/api";
import type { AssetExposureItem, RiskAssessmentItem } from "@/types/floodlens";

export function CriticalAssetsPanel() {
  const [exposures, setExposures] = useState<AssetExposureItem[]>([]);
  const [risks, setRisks] = useState<RiskAssessmentItem[]>([]);
  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState(true);
  const [assessing, setAssessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [exp, rsk] = await Promise.all([
        fetchAssetExposures(),
        fetchRiskPriorityList(),
      ]);
      setExposures(exp);
      setRisks(rsk);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load exposure & risk data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRunAssessment = async () => {
    setAssessing(true);
    setError(null);
    try {
      const res = await runRiskAssessment();
      setBanner(
        `Assessed ${res.segments_assessed} road segment(s) and ${res.assets_assessed} public facilities (${res.model_version}).`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Risk assessment failed.");
    } finally {
      setAssessing(false);
    }
  };

  const filteredExposures =
    categoryFilter === "ALL"
      ? exposures
      : exposures.filter((e) => e.exposure_category === categoryFilter);

  const physicallyAffected = exposures.filter(
    (e) => e.exposure_category === "PHYSICALLY_AFFECTED"
  ).length;
  const accessAtRisk = exposures.filter(
    (e) => e.exposure_category === "ACCESS_AT_RISK"
  ).length;
  const insufficientInfo = exposures.filter(
    (e) => e.exposure_category === "INSUFFICIENT_INFO"
  ).length;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
            <Building2 className="h-5 w-5 text-blue-600" />
            Critical Infrastructure Exposure &amp; Street Risk Priority
          </h1>
          <p className="text-xs text-slate-600">
            Geospatial and road-connectivity exposure for Wakad hospitals, schools, and civic
            facilities. Missing data is explicitly marked UNKNOWN / INSUFFICIENT_INFO.
          </p>
        </div>

        <button
          type="button"
          onClick={handleRunAssessment}
          disabled={assessing}
          className="inline-flex items-center gap-2 rounded-lg bg-black px-4 py-2.5 text-xs font-semibold text-white hover:bg-neutral-800 disabled:opacity-60 self-start"
        >
          {assessing ? (
            <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
          ) : (
            <RefreshCw className="h-4 w-4 text-blue-400" />
          )}
          Run Risk &amp; Exposure Engine
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}
      {banner && (
        <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-3 text-xs text-blue-900">
          {banner}
        </div>
      )}

      {/* Exposure Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl bg-white border border-rose-200 p-4 shadow-xs">
          <div className="text-xs font-semibold uppercase text-rose-700">
            Physically Affected
          </div>
          <div className="text-3xl font-bold text-slate-900 mt-1">{physicallyAffected}</div>
          <div className="text-xs text-slate-500 mt-0.5">
            Active incident within 60 m of asset
          </div>
        </div>
        <div className="rounded-xl bg-white border border-amber-200 p-4 shadow-xs">
          <div className="text-xs font-semibold uppercase text-amber-700">
            Access Route At Risk
          </div>
          <div className="text-3xl font-bold text-slate-900 mt-1">{accessAtRisk}</div>
          <div className="text-xs text-slate-500 mt-0.5">
            Connected approach road affected
          </div>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-4 shadow-xs">
          <div className="text-xs font-semibold uppercase text-slate-600 flex items-center gap-1">
            <ShieldQuestion className="h-3.5 w-3.5" />
            Insufficient Information
          </div>
          <div className="text-3xl font-bold text-slate-900 mt-1">{insufficientInfo}</div>
          <div className="text-xs text-slate-500 mt-0.5">
            No active corridor observations (not assumed safe)
          </div>
        </div>
      </div>

      {/* Street-Level Risk Priority Table */}
      <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Activity className="h-4 w-4 text-blue-600" />
            Street-Level Risk Priority Queue (Rule-Based v1.0)
          </h2>
          <span className="text-xs text-slate-500">{risks.length} assessed segments</span>
        </div>

        {risks.length === 0 && !loading ? (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-600">
            No risk assessments computed yet. Click &ldquo;Run Risk &amp; Exposure Engine&rdquo;
            above to evaluate current Wakad corridors.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2.5">Road Segment</th>
                  <th className="px-3 py-2.5">Priority</th>
                  <th className="px-3 py-2.5">Score</th>
                  <th className="px-3 py-2.5">Evidence Quality</th>
                  <th className="px-3 py-2.5">Factor Breakdown (incl. UNKNOWN)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {risks.slice(0, 20).map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-medium text-slate-900">
                      {r.road_name || `Unnamed (${r.highway_type})`}
                      <div className="text-[11px] text-slate-500">
                        Access: {r.accessibility_status}
                      </div>
                    </td>
                    <td className="px-3 py-2.5">
                      <span
                        className={`rounded-full px-2 py-0.5 font-semibold ${
                          r.priority_category === "CRITICAL" || r.priority_category === "HIGH"
                            ? "bg-rose-100 text-rose-800"
                            : r.priority_category === "MEDIUM"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {r.priority_category}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 font-mono font-semibold text-slate-800">
                      {r.risk_score !== null ? `${r.risk_score} / 100` : "UNKNOWN"}
                    </td>
                    <td className="px-3 py-2.5 text-slate-600">{r.evidence_quality}</td>
                    <td className="px-3 py-2.5 text-[11px] text-slate-600 space-y-0.5">
                      <div>
                        Waterlogging:{" "}
                        <strong>
                          {String(r.contributing_factors.waterlogging_severity?.status || "UNKNOWN")}
                        </strong>
                      </div>
                      <div>
                        Rainfall:{" "}
                        <span className="text-slate-500">
                          {String(r.contributing_factors.rainfall_context?.status || "UNKNOWN")}
                        </span>{" "}
                        · Elevation:{" "}
                        <span className="text-slate-500">
                          {String(r.contributing_factors.elevation_context?.status || "UNKNOWN")}
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Asset Exposure Table */}
      <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Wakad Public Infrastructure Exposure ({filteredExposures.length})
          </h2>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-800"
          >
            <option value="ALL">All Exposure Categories</option>
            <option value="PHYSICALLY_AFFECTED">PHYSICALLY_AFFECTED</option>
            <option value="ACCESS_AT_RISK">ACCESS_AT_RISK</option>
            <option value="INSUFFICIENT_INFO">INSUFFICIENT_INFO</option>
          </select>
        </div>

        {filteredExposures.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-600">
            No asset exposure records yet. Click &ldquo;Run Risk &amp; Exposure Engine&rdquo; to
            assess all 86 Wakad facilities.
          </div>
        ) : (
          <div className="overflow-x-auto max-h-96 overflow-y-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500 sticky top-0">
                <tr>
                  <th className="px-3 py-2.5">Facility</th>
                  <th className="px-3 py-2.5">Category</th>
                  <th className="px-3 py-2.5">Exposure Status</th>
                  <th className="px-3 py-2.5">Reason / Access Roads</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredExposures.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-medium text-slate-900">
                      {item.asset_name}
                    </td>
                    <td className="px-3 py-2.5 uppercase text-[11px] text-slate-600">
                      {item.asset_category.replace("_", " ")}
                    </td>
                    <td className="px-3 py-2.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          item.exposure_category === "PHYSICALLY_AFFECTED"
                            ? "bg-rose-100 text-rose-800"
                            : item.exposure_category === "ACCESS_AT_RISK"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {item.exposure_category}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-slate-600">
                      {item.explanation?.reason || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 flex items-start gap-2 text-[11px] text-amber-900">
          <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
          <span>
            Rule-based decision support only: not scientifically calibrated against historical
            hydrodynamic flood gauges.
          </span>
        </div>
      </div>
    </div>
  );
}
