"use client";

import { memo, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import {
  CircleMarker,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import {
  AlertTriangle,
  Building2,
  Crosshair,
  Layers,
  MapPin,
  Plus,
  Search,
  X,
} from "lucide-react";
import type {
  AssetFeature,
  AssetFeatureCollection,
  Incident,
  RoadFeature,
  RoadFeatureCollection,
} from "@/types/floodlens";

interface WakadMapProps {
  roads: RoadFeatureCollection | null;
  assets: AssetFeatureCollection | null;
  incidents: Incident[];
  loading: boolean;
  canVerify?: boolean;
  onStartReportAt: (lat: number, lng: number) => void;
  onVerifyIncident?: (incident: Incident) => void;
}

type SelectedItem =
  | { kind: "road"; item: RoadFeature }
  | { kind: "incident"; item: Incident }
  | { kind: "asset"; item: AssetFeature }
  | null;

const WAKAD_CENTER: [number, number] = [18.5987, 73.7604];

function roadStyle(highwayType: string, accessibilityStatus: string) {
  if (accessibilityStatus === "CLOSED" || accessibilityStatus === "RESTRICTED") {
    return { color: "#dc2626", weight: 4.5, opacity: 0.95 };
  }
  if (accessibilityStatus === "CAUTION") {
    return { color: "#d97706", weight: 3.5, opacity: 0.9 };
  }
  if (highwayType === "motorway" || highwayType === "trunk" || highwayType === "primary") {
    return { color: "#0f172a", weight: 3.2, opacity: 0.85 };
  }
  if (highwayType === "secondary" || highwayType === "primary_link" || highwayType === "trunk_link") {
    return { color: "#1e3a8a", weight: 2.6, opacity: 0.8 };
  }
  if (highwayType === "tertiary" || highwayType === "secondary_link" || highwayType === "tertiary_link") {
    return { color: "#334155", weight: 2.0, opacity: 0.72 };
  }
  return { color: "#64748b", weight: 1.3, opacity: 0.55 };
}

function assetColor(category: string): string {
  switch (category) {
    case "hospital":
      return "#e11d48";
    case "clinic":
      return "#fb7185";
    case "school":
      return "#4f46e5";
    case "fire_station":
      return "#ea580c";
    case "police":
      return "#0284c7";
    default:
      return "#0d9488";
  }
}

function incidentColor(status: string, severity: string): string {
  if (status === "VERIFIED") return "#dc2626";
  if (status === "STALE") return "#64748b";
  if (severity === "SEVERE") return "#ea580c";
  return "#d97706";
}

function MapFlyController({
  target,
  onDone,
}: {
  target: [number, number] | null;
  onDone: () => void;
}) {
  const map = useMap();
  useEffect(() => {
    if (target) {
      map.setView(target, 16, { animate: true });
      onDone();
    }
  }, [target, map, onDone]);
  return null;
}

function MapClickHandler({
  pickMode,
  onPick,
}: {
  pickMode: boolean;
  onPick: (lat: number, lng: number) => void;
}) {
  useMapEvents({
    click(e) {
      if (pickMode) {
        onPick(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
      }
    },
  });
  return null;
}

/**
 * Renders up to thousands of OSM road segments inside a single Canvas-backed
 * L.geoJSON layer so panning, zooming, and clicking remain 60 FPS.
 */
const WakadRoadsGeoJsonLayer = memo(function WakadRoadsGeoJsonLayer({
  features,
  pickMode,
  onSelectRoad,
}: {
  features: RoadFeature[];
  pickMode: boolean;
  onSelectRoad: (road: RoadFeature) => void;
}) {
  const map = useMap();
  const pickModeRef = useRef(pickMode);
  const onSelectRef = useRef(onSelectRoad);

  useEffect(() => {
    pickModeRef.current = pickMode;
  }, [pickMode]);

  useEffect(() => {
    onSelectRef.current = onSelectRoad;
  }, [onSelectRoad]);

  useEffect(() => {
    if (!features.length) return;

    const layer = L.geoJSON(
      {
        type: "FeatureCollection",
        features,
      } as unknown as GeoJSON.FeatureCollection,
      {
        style: (feature) => {
          const props = (feature?.properties || {}) as RoadFeature["properties"];
          return roadStyle(props.highway_type, props.accessibility_status);
        },
        onEachFeature: (feature, leafletLayer) => {
          leafletLayer.on("click", () => {
            if (!pickModeRef.current) {
              onSelectRef.current(feature as unknown as RoadFeature);
            }
          });
        },
      }
    );

    layer.addTo(map);
    return () => {
      map.removeLayer(layer);
    };
  }, [features, map]);

  return null;
});

export default function WakadMap({
  roads,
  assets,
  incidents,
  loading,
  canVerify = false,
  onStartReportAt,
  onVerifyIncident,
}: WakadMapProps) {
  const [showRoads, setShowRoads] = useState(true);
  const [showIncidents, setShowIncidents] = useState(true);
  const [showHospitals, setShowHospitals] = useState(true);
  const [showSchools, setShowSchools] = useState(true);
  const [showOtherAssets, setShowOtherAssets] = useState(true);
  const [roadFilter, setRoadFilter] = useState<"all" | "arterial" | "collector" | "local">("all");
  const [incidentFilter, setIncidentFilter] = useState<"ALL" | "VERIFIED" | "UNVERIFIED">("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const deferredSearch = useDeferredValue(searchQuery);
  const [flyTarget, setFlyTarget] = useState<[number, number] | null>(null);
  const [pickMode, setPickMode] = useState(false);
  const [selected, setSelected] = useState<SelectedItem>(null);
  const [showLegend, setShowLegend] = useState(true);

  const filteredRoads = useMemo(() => {
    if (!roads || !showRoads) return [];
    if (roadFilter === "all") return roads.features;
    return roads.features.filter((f) => {
      const h = f.properties.highway_type;
      if (roadFilter === "arterial") {
        return ["motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"].includes(h);
      }
      if (roadFilter === "collector") {
        return ["tertiary", "tertiary_link", "unclassified"].includes(h);
      }
      return ["residential", "living_street", "service"].includes(h);
    });
  }, [roads, showRoads, roadFilter]);

  const filteredAssets = useMemo(() => {
    if (!assets) return [];
    return assets.features.filter((a) => {
      const cat = a.properties.category;
      if (cat === "hospital" || cat === "clinic") return showHospitals;
      if (cat === "school") return showSchools;
      return showOtherAssets;
    });
  }, [assets, showHospitals, showSchools, showOtherAssets]);

  const filteredIncidents = useMemo(() => {
    if (!showIncidents) return [];
    if (incidentFilter === "ALL") return incidents;
    return incidents.filter((inc) => inc.verification_status === incidentFilter);
  }, [incidents, showIncidents, incidentFilter]);

  const searchResults = useMemo(() => {
    const q = deferredSearch.trim().toLowerCase();
    if (q.length < 2) return [];
    const results: { label: string; sub: string; coords: [number, number] }[] = [];

    for (const a of assets?.features || []) {
      if (a.properties.name.toLowerCase().includes(q)) {
        const [lng, lat] = a.geometry.coordinates;
        results.push({
          label: a.properties.name,
          sub: a.properties.category.replace("_", " "),
          coords: [lat, lng],
        });
      }
      if (results.length >= 6) break;
    }

    const seenRoads = new Set<string>();
    for (const r of roads?.features || []) {
      const name = r.properties.name;
      if (name && name.toLowerCase().includes(q) && !seenRoads.has(name)) {
        seenRoads.add(name);
        const mid = r.geometry.coordinates[Math.floor(r.geometry.coordinates.length / 2)];
        results.push({
          label: name,
          sub: `Road (${r.properties.highway_type})`,
          coords: [mid[1], mid[0]],
        });
      }
      if (results.length >= 10) break;
    }

    return results;
  }, [deferredSearch, assets, roads]);

  const selectedRoadPositions = useMemo(() => {
    if (selected?.kind !== "road") return null;
    return selected.item.geometry.coordinates.map(
      ([lng, lat]) => [lat, lng] as [number, number]
    );
  }, [selected]);

  return (
    <div className="relative flex h-[calc(100vh-4rem)] flex-col lg:flex-row overflow-hidden">
      {/* Main Map Area */}
      <div className="relative flex-1 min-w-0 h-full bg-slate-200 overflow-hidden">
        {/* Top Floating Controls */}
        <div className="absolute top-3 left-3 right-3 z-[400] flex flex-wrap items-start justify-between gap-2 pointer-events-none">
          <div className="flex flex-wrap gap-2 pointer-events-auto">
            <div className="relative w-56 sm:w-64">
              <div className="flex items-center rounded-lg bg-white/95 backdrop-blur border border-slate-300 shadow-md px-3 py-2">
                <Search className="h-4 w-4 text-slate-400 mr-2 shrink-0" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search Wakad roads or facilities..."
                  className="w-full bg-transparent text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery("")}
                    className="text-slate-400 hover:text-slate-700"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
              {searchResults.length > 0 && (
                <div className="mt-1 rounded-lg bg-white border border-slate-200 shadow-lg divide-y divide-slate-100 max-h-56 overflow-y-auto">
                  {searchResults.map((res, idx) => (
                    <button
                      key={`${res.label}-${idx}`}
                      type="button"
                      onClick={() => {
                        setFlyTarget(res.coords);
                        setSearchQuery("");
                      }}
                      className="w-full px-3 py-2 text-left hover:bg-blue-50 flex items-center justify-between gap-2"
                    >
                      <span className="text-xs font-medium text-slate-900 truncate">
                        {res.label}
                      </span>
                      <span className="text-[10px] uppercase text-slate-500 shrink-0">
                        {res.sub}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <select
              value={roadFilter}
              onChange={(e) => setRoadFilter(e.target.value as typeof roadFilter)}
              className="rounded-lg bg-white/95 backdrop-blur border border-slate-300 shadow-md px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none"
              aria-label="Filter road classification"
            >
              <option value="all">All Wakad Roads ({roads?.features.length ?? 0})</option>
              <option value="arterial">Arterial (Trunk/Primary/Secondary)</option>
              <option value="collector">Collector (Tertiary/Unclassified)</option>
              <option value="local">Local Streets (Residential/Service)</option>
            </select>

            <select
              value={incidentFilter}
              onChange={(e) => setIncidentFilter(e.target.value as typeof incidentFilter)}
              className="rounded-lg bg-white/95 backdrop-blur border border-slate-300 shadow-md px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none"
              aria-label="Filter incidents"
            >
              <option value="ALL">All Incidents ({incidents.length})</option>
              <option value="VERIFIED">Verified Only</option>
              <option value="UNVERIFIED">Unverified Only</option>
            </select>
          </div>

          <div className="flex items-center gap-2 pointer-events-auto">
            <button
              type="button"
              onClick={() => setPickMode((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold shadow-md transition-colors ${
                pickMode
                  ? "bg-amber-500 text-slate-950 hover:bg-amber-400"
                  : "bg-blue-600 text-white hover:bg-blue-700"
              }`}
            >
              {pickMode ? (
                <>
                  <Crosshair className="h-3.5 w-3.5" />
                  Click Map to Drop Pin (Cancel)
                </>
              ) : (
                <>
                  <Plus className="h-3.5 w-3.5 text-white" />
                  Report on Map
                </>
              )}
            </button>

            <button
              type="button"
              onClick={() => setShowLegend((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-white/95 border border-slate-300 px-3 py-2 text-xs font-medium text-slate-800 shadow-md hover:bg-slate-50"
            >
              <Layers className="h-3.5 w-3.5 text-blue-600" />
              Layers &amp; Legend
            </button>
          </div>
        </div>

        {pickMode && (
          <div className="absolute top-16 left-1/2 -translate-x-1/2 z-[400] rounded-full bg-amber-500 px-4 py-1.5 text-xs font-semibold text-slate-950 shadow-lg">
            Click anywhere on the Wakad map to report waterlogging at that exact location
          </div>
        )}

        {loading && !roads && (
          <div className="absolute bottom-4 right-4 z-[500] rounded-full bg-white border border-neutral-200 px-3.5 py-1.5 shadow-md text-[11px] font-semibold text-black">
            Loading Wakad roads…
          </div>
        )}

        <MapContainer
          center={WAKAD_CENTER}
          zoom={14}
          preferCanvas={true}
          className={`h-full w-full ${pickMode ? "cursor-crosshair" : ""}`}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            updateWhenIdle={true}
            keepBuffer={4}
          />

          <MapFlyController target={flyTarget} onDone={() => setFlyTarget(null)} />
          <MapClickHandler
            pickMode={pickMode}
            onPick={(lat, lng) => {
              setPickMode(false);
              onStartReportAt(lat, lng);
            }}
          />

          <WakadRoadsGeoJsonLayer
            features={filteredRoads}
            pickMode={pickMode}
            onSelectRoad={(road) => setSelected({ kind: "road", item: road })}
          />

          {selectedRoadPositions && (
            <Polyline
              positions={selectedRoadPositions}
              pathOptions={{ color: "#0284c7", weight: 6.5, opacity: 1 }}
            />
          )}

          {filteredAssets.map((asset) => {
            const [lng, lat] = asset.geometry.coordinates;
            const color = assetColor(asset.properties.category);
            return (
              <CircleMarker
                key={asset.properties.id}
                center={[lat, lng]}
                radius={5.5}
                pathOptions={{
                  color: "#ffffff",
                  weight: 1.5,
                  fillColor: color,
                  fillOpacity: 0.9,
                }}
                eventHandlers={{
                  click: () => {
                    if (!pickMode) setSelected({ kind: "asset", item: asset });
                  },
                }}
              >
                <Popup>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-slate-900">{asset.properties.name}</div>
                    <div className="uppercase text-[10px] font-bold text-slate-500">
                      {asset.properties.category.replace("_", " ")}
                    </div>
                    <div className="text-[11px] text-slate-600">
                      Exposure: {asset.properties.exposure_status}
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}

          {filteredIncidents.map((inc) => {
            const color = incidentColor(inc.verification_status, inc.severity);
            return (
              <CircleMarker
                key={inc.id}
                center={[inc.latitude, inc.longitude]}
                radius={9}
                pathOptions={{
                  color: inc.verification_status === "VERIFIED" ? "#7f1d1d" : "#78350f",
                  weight: 2.5,
                  dashArray: inc.verification_status === "VERIFIED" ? undefined : "3 3",
                  fillColor: color,
                  fillOpacity: 0.92,
                }}
                eventHandlers={{
                  click: () => {
                    if (!pickMode) setSelected({ kind: "incident", item: inc });
                  },
                }}
              >
                <Popup>
                  <div className="text-xs space-y-1 max-w-[220px]">
                    <div className="font-mono text-[10px] font-bold text-slate-500">
                      {inc.incident_code}
                    </div>
                    <div className="font-semibold text-slate-900">{inc.title}</div>
                    <div className="text-[11px] text-slate-700">
                      Status: <strong>{inc.verification_status}</strong> · Severity:{" "}
                      <strong>{inc.severity}</strong>
                    </div>
                    {inc.is_demo && (
                      <div className="inline-block rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-bold text-purple-800">
                        DEMO DATA
                      </div>
                    )}
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}
        </MapContainer>

        {showLegend && (
          <div className="absolute bottom-4 left-3 z-[400] w-64 rounded-xl bg-white/95 backdrop-blur border border-slate-200 shadow-lg p-3.5 text-xs space-y-3">
            <div className="font-semibold text-slate-900 flex items-center justify-between">
              <span>Map Layers &amp; Legend</span>
              <button
                type="button"
                onClick={() => setShowLegend(false)}
                className="text-slate-400 hover:text-slate-700"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="space-y-1.5">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showRoads}
                  onChange={(e) => setShowRoads(e.target.checked)}
                />
                <span className="inline-block h-1 w-4 bg-slate-800 rounded" />
                <span className="text-slate-700">OSM Road Network</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showIncidents}
                  onChange={(e) => setShowIncidents(e.target.checked)}
                />
                <span className="inline-block h-3 w-3 rounded-full bg-amber-500 border border-amber-900" />
                <span className="text-slate-700">Waterlogging Incidents</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showHospitals}
                  onChange={(e) => setShowHospitals(e.target.checked)}
                />
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-rose-600" />
                <span className="text-slate-700">Hospitals &amp; Clinics</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showSchools}
                  onChange={(e) => setShowSchools(e.target.checked)}
                />
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-indigo-600" />
                <span className="text-slate-700">Schools &amp; Colleges</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showOtherAssets}
                  onChange={(e) => setShowOtherAssets(e.target.checked)}
                />
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-teal-600" />
                <span className="text-slate-700">Police / Fire / Civic</span>
              </label>
            </div>

            <div className="border-t border-slate-100 pt-2 text-[10px] text-slate-500 space-y-1">
              <div className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-red-600" />
                <span>Verified Incident (solid ring)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-amber-500 border border-dashed border-amber-900" />
                <span>Unverified Report (dashed ring)</span>
              </div>
              <div className="pt-1 text-slate-400">
                Source: {roads?.metadata.source || "OpenStreetMap"} · ODbL
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Right-hand GIS Inspector Panel */}
      <div className="w-full lg:w-80 shrink-0 border-t lg:border-t-0 lg:border-l border-slate-200 bg-white overflow-y-auto p-5 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h2 className="text-sm font-semibold text-slate-900">GIS Feature Inspector</h2>
          {selected && (
            <button
              type="button"
              onClick={() => setSelected(null)}
              className="text-xs text-slate-500 hover:text-slate-800"
            >
              Clear
            </button>
          )}
        </div>

        {!selected && (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-xs text-slate-600 space-y-2">
            <p className="font-semibold text-slate-800">Click any feature on the Wakad map</p>
            <p>
              Select a road segment to inspect its real OpenStreetMap classification, surface,
              length, and current accessibility status — or select an incident or civic facility.
            </p>
            <div className="pt-2 border-t border-slate-200 text-[11px] text-slate-500 space-y-1">
              <div>Roads loaded: {roads?.features.length ?? 0}</div>
              <div>Civic assets loaded: {assets?.features.length ?? 0}</div>
              <div>DB incidents: {incidents.length}</div>
            </div>
          </div>
        )}

        {selected?.kind === "road" && (
          <div className="space-y-3 text-xs">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-700">
              <MapPin className="h-3.5 w-3.5 text-blue-600" />
              OpenStreetMap Road Segment
            </div>
            <h3 className="text-base font-semibold text-slate-900">
              {selected.item.properties.name || "Unnamed Road Segment"}
            </h3>
            <dl className="grid grid-cols-2 gap-2.5 rounded-xl bg-slate-50 border border-slate-200 p-3.5">
              <div>
                <dt className="text-[10px] uppercase text-slate-500">OSM Way ID</dt>
                <dd className="font-mono font-semibold text-slate-800">
                  {selected.item.properties.osm_way_id}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Classification</dt>
                <dd className="font-semibold text-slate-800">
                  {selected.item.properties.highway_type}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Accessibility</dt>
                <dd className="font-semibold text-slate-800">
                  {selected.item.properties.accessibility_status}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Length</dt>
                <dd className="font-mono font-semibold text-slate-800">
                  {selected.item.properties.length_meters
                    ? `${selected.item.properties.length_meters} m`
                    : "UNKNOWN"}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Surface</dt>
                <dd className="text-slate-800">
                  {selected.item.properties.surface || "UNKNOWN"}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Lanes / Oneway</dt>
                <dd className="text-slate-800">
                  {selected.item.properties.lanes ?? "?"} /{" "}
                  {selected.item.properties.oneway ? "Yes" : "No"}
                </dd>
              </div>
            </dl>
            <button
              type="button"
              onClick={() => {
                const coords = selected.item.geometry.coordinates;
                const mid = coords[Math.floor(coords.length / 2)];
                onStartReportAt(mid[1], mid[0]);
              }}
              className="w-full rounded-lg bg-blue-600 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              Report Waterlogging on This Road
            </button>
          </div>
        )}

        {selected?.kind === "incident" && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-1 text-[11px] font-semibold text-amber-900">
                <AlertTriangle className="h-3.5 w-3.5" />
                {selected.item.verification_status}
              </span>
              {selected.item.is_demo && (
                <span className="rounded bg-purple-100 px-2 py-0.5 text-[10px] font-bold text-purple-800">
                  DEMO DATA
                </span>
              )}
            </div>
            <div className="font-mono text-[11px] text-slate-500">
              {selected.item.incident_code}
            </div>
            <h3 className="text-base font-semibold text-slate-900">{selected.item.title}</h3>
            {selected.item.description && (
              <p className="text-slate-600 leading-relaxed">{selected.item.description}</p>
            )}
            <dl className="grid grid-cols-2 gap-2.5 rounded-xl bg-slate-50 border border-slate-200 p-3.5">
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Severity</dt>
                <dd className="font-semibold text-slate-800">{selected.item.severity}</dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Priority</dt>
                <dd className="font-semibold text-slate-800">{selected.item.priority_level}</dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Reports Linked</dt>
                <dd className="font-mono font-semibold text-slate-800">
                  {selected.item.report_count}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Snapped Road</dt>
                <dd className="text-slate-800">{selected.item.road_name || "Unsnapped"}</dd>
              </div>
              <div className="col-span-2">
                <dt className="text-[10px] uppercase text-slate-500">Last Observed</dt>
                <dd className="text-slate-800">
                  {new Date(selected.item.last_observed_at).toLocaleString()}
                </dd>
              </div>
            </dl>
            {canVerify && onVerifyIncident && (
              <button
                type="button"
                onClick={() => onVerifyIncident(selected.item)}
                className="w-full rounded-lg bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                Verify / Update Incident Status
              </button>
            )}
          </div>
        )}

        {selected?.kind === "asset" && (
          <div className="space-y-3 text-xs">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-800">
              <Building2 className="h-3.5 w-3.5" />
              Public Infrastructure
            </div>
            <h3 className="text-base font-semibold text-slate-900">
              {selected.item.properties.name}
            </h3>
            <dl className="space-y-2 rounded-xl bg-slate-50 border border-slate-200 p-3.5">
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Category</dt>
                <dd className="font-semibold uppercase text-slate-800">
                  {selected.item.properties.category.replace("_", " ")}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Exposure Status</dt>
                <dd className="font-semibold text-slate-800">
                  {selected.item.properties.exposure_status}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Address</dt>
                <dd className="text-slate-700">
                  {selected.item.properties.address || "Not tagged in OpenStreetMap"}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] uppercase text-slate-500">Data Source</dt>
                <dd className="text-slate-600">{selected.item.properties.data_source}</dd>
              </div>
            </dl>
          </div>
        )}
      </div>
    </div>
  );
}
