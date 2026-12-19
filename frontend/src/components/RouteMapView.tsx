"use client";

import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from "react-leaflet";
import type { Incident, RouteOptionItem } from "@/types/floodlens";

interface RouteMapViewProps {
  origin: [number, number];
  destination: [number, number];
  routes: RouteOptionItem[];
  incidents: Incident[];
}

const ROUTE_COLORS: Record<string, string> = {
  HAZARD_AWARE_PRIMARY: "#0284c7",
  SHORTEST_BASELINE: "#64748b",
  ALTERNATIVE_DETOUR: "#0d9488",
};

export default function RouteMapView({
  origin,
  destination,
  routes,
  incidents,
}: RouteMapViewProps) {
  return (
    <MapContainer
      center={[(origin[0] + destination[0]) / 2, (origin[1] + destination[1]) / 2]}
      zoom={14}
      className="h-full w-full"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      {routes.map((route) => {
        const positions = route.geometry.coordinates.map(
          ([lng, lat]) => [lat, lng] as [number, number]
        );
        const isPrimary = route.strategy === "HAZARD_AWARE_PRIMARY";
        return (
          <Polyline
            key={route.strategy}
            positions={positions}
            pathOptions={{
              color: ROUTE_COLORS[route.strategy] || "#0284c7",
              weight: isPrimary ? 6 : 4,
              opacity: isPrimary ? 0.92 : 0.75,
              dashArray: isPrimary ? undefined : "6 6",
            }}
          >
            <Popup>
              <div className="text-xs space-y-1">
                <div className="font-semibold">{route.label}</div>
                <div>
                  {(route.distance_meters / 1000).toFixed(2)} km · ~{route.estimated_minutes} min
                </div>
              </div>
            </Popup>
          </Polyline>
        );
      })}

      {incidents.map((inc) => (
        <CircleMarker
          key={inc.id}
          center={[inc.latitude, inc.longitude]}
          radius={7}
          pathOptions={{
            color: "#7f1d1d",
            weight: 2,
            fillColor: inc.verification_status === "VERIFIED" ? "#dc2626" : "#f59e0b",
            fillOpacity: 0.9,
          }}
        >
          <Popup>
            <div className="text-xs">
              <strong>{inc.incident_code}</strong>: {inc.title} ({inc.verification_status})
            </div>
          </Popup>
        </CircleMarker>
      ))}

      <CircleMarker
        center={origin}
        radius={8}
        pathOptions={{ color: "#ffffff", weight: 2, fillColor: "#16a34a", fillOpacity: 1 }}
      >
        <Popup>Origin</Popup>
      </CircleMarker>

      <CircleMarker
        center={destination}
        radius={8}
        pathOptions={{ color: "#ffffff", weight: 2, fillColor: "#dc2626", fillOpacity: 1 }}
      >
        <Popup>Destination</Popup>
      </CircleMarker>
    </MapContainer>
  );
}
