"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { AlertTriangle, Loader2, Navigation, Route } from "lucide-react";
import { analyzeWakadRoutes } from "@/lib/api";
import type {
  AssetFeatureCollection,
  Incident,
  RouteAnalyzeResponse,
} from "@/types/floodlens";

const RouteMapView = dynamic(() => import("@/components/RouteMapView"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full items-center justify-center bg-slate-100 text-xs text-slate-500">
      Loading Wakad routing map...
    </div>
  ),
});

interface RouteAnalysisPanelProps {
  assets: AssetFeatureCollection | null;
  incidents: Incident[];
}

export function RouteAnalysisPanel({ assets, incidents }: RouteAnalysisPanelProps) {
  const [originLat, setOriginLat] = useState(18.5915);
  const [originLng, setOriginLng] = useState(73.7515);
  const [destLat, setDestLat] = useState(18.6055);
  const [destLng, setDestLng] = useState(73.7705);
  const [avoidHazards, setAvoidHazards] = useState(true);
  const [result, setResult] = useState<RouteAnalyzeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const hospitals = (assets?.features || []).filter(
    (a) => a.properties.category === "hospital" || a.properties.category === "fire_station"
  );

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await analyzeWakadRoutes({
        origin_lat: Number(originLat),
        origin_lng: Number(originLng),
        dest_lat: Number(destLat),
        dest_lng: Number(destLng),
        avoid_reported_hazards: avoidHazards,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Route analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
          <Route className="h-5 w-5 text-blue-600" />
          Wakad Road Network Route Impact Analysis
        </h1>
        <p className="text-xs text-slate-600">
          Computes hazard-aware routes across the OpenStreetMap Wakad road network, avoiding
          confirmed closures and comparing alternative corridors.
        </p>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Controls & Route Comparison Cards */}
        <div className="lg:col-span-5 space-y-4">
          <form
            onSubmit={handleAnalyze}
            className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4 text-xs"
          >
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Origin Lat</label>
                <input
                  type="number"
                  step="0.0001"
                  value={originLat}
                  onChange={(e) => setOriginLat(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Origin Lng</label>
                <input
                  type="number"
                  step="0.0001"
                  value={originLng}
                  onChange={(e) => setOriginLng(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Destination Lat</label>
                <input
                  type="number"
                  step="0.0001"
                  value={destLat}
                  onChange={(e) => setDestLat(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Destination Lng</label>
                <input
                  type="number"
                  step="0.0001"
                  value={destLng}
                  onChange={(e) => setDestLng(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono"
                />
              </div>
            </div>

            {hospitals.length > 0 && (
              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  Quick-Set Destination to Wakad Hospital / Facility
                </label>
                <select
                  defaultValue=""
                  onChange={(e) => {
                    const chosen = hospitals.find((h) => h.properties.id === e.target.value);
                    if (chosen) {
                      setDestLng(Number(chosen.geometry.coordinates[0].toFixed(5)));
                      setDestLat(Number(chosen.geometry.coordinates[1].toFixed(5)));
                    }
                  }}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-slate-800"
                >
                  <option value="">Choose hospital / emergency facility...</option>
                  {hospitals.map((h) => (
                    <option key={h.properties.id} value={h.properties.id}>
                      {h.properties.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <label className="flex items-center gap-2 cursor-pointer text-slate-700">
              <input
                type="checkbox"
                checked={avoidHazards}
                onChange={(e) => setAvoidHazards(e.target.checked)}
              />
              <span>Penalize / avoid reported waterlogging hazards</span>
            </label>

            <button
              type="submit"
              disabled={loading}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 py-2.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Navigation className="h-4 w-4" />
              )}
              Analyze Wakad Routes
            </button>
          </form>

          {result && (
            <div className="space-y-3">
              <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 flex items-start gap-2 text-[11px] text-amber-900">
                <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                <span>{result.safety_disclaimer}</span>
              </div>

              {result.routes.map((route) => (
                <div
                  key={route.strategy}
                  className="rounded-xl bg-white border border-slate-200 shadow-xs p-4 text-xs space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{route.label}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        route.passable
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-rose-100 text-rose-800"
                      }`}
                    >
                      {route.passable ? "NO CONFIRMED CLOSURE" : "CROSSES CLOSED ROAD"}
                    </span>
                  </div>
                  <div className="font-mono text-slate-700">
                    {(route.distance_meters / 1000).toFixed(2)} km · ~{route.estimated_minutes} min
                  </div>
                  {route.warnings.length > 0 && (
                    <div className="rounded-lg bg-amber-50 border border-amber-200 p-2 text-[11px] text-amber-900">
                      {route.warnings.join(" · ")}
                    </div>
                  )}
                  <div className="text-[11px] text-slate-500">
                    Corridors: {route.road_names.slice(0, 6).join(" → ")}
                    {route.road_names.length > 6 ? " …" : ""}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Route Map View */}
        <div className="lg:col-span-7 h-[540px] rounded-xl overflow-hidden border border-slate-200 bg-white shadow-xs">
          <RouteMapView
            origin={[originLat, originLng]}
            destination={[destLat, destLng]}
            routes={result?.routes || []}
            incidents={incidents}
          />
        </div>
      </div>
    </div>
  );
}
