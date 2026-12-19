"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  HelpCircle,
  LogIn,
  LogOut,
  Menu,
  RefreshCw,
  Shield,
} from "lucide-react";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { type NavSectionId, Sidebar } from "@/components/Sidebar";
import {
  clearStoredToken,
  fetchAssets,
  fetchHealth,
  fetchIncidents,
  fetchMe,
  fetchOverview,
  fetchReports,
  fetchRoads,
  getStoredToken,
} from "@/lib/api";
import type {
  AssetFeatureCollection,
  HealthResponse,
  Incident,
  OverviewStats,
  Report,
  RoadFeatureCollection,
  User,
} from "@/types/floodlens";

const PanelLoader = () => (
  <div className="p-6 max-w-7xl mx-auto">
    <div className="h-32 rounded-xl bg-white border border-slate-200 animate-pulse" />
  </div>
);

const WakadMap = dynamic(() => import("@/components/WakadMap"), {
  ssr: false,
  loading: () => (
    <div className="flex h-[calc(100vh-4rem)] items-center justify-center bg-slate-100 text-sm text-slate-500">
      Initializing Leaflet GIS workspace...
    </div>
  ),
});

const OverviewPanel = dynamic(
  () => import("@/components/OverviewPanel").then((m) => m.OverviewPanel),
  { loading: PanelLoader }
);
const ReportsTable = dynamic(
  () => import("@/components/ReportsAndIncidentsTable").then((m) => m.ReportsTable),
  { loading: PanelLoader }
);
const IncidentsTable = dynamic(
  () => import("@/components/ReportsAndIncidentsTable").then((m) => m.IncidentsTable),
  { loading: PanelLoader }
);
const AiIntelligencePanel = dynamic(
  () => import("@/components/AiIntelligencePanel").then((m) => m.AiIntelligencePanel),
  { loading: PanelLoader }
);
const CriticalAssetsPanel = dynamic(
  () => import("@/components/CriticalAssetsPanel").then((m) => m.CriticalAssetsPanel),
  { loading: PanelLoader }
);
const RouteAnalysisPanel = dynamic(
  () => import("@/components/RouteAnalysisPanel").then((m) => m.RouteAnalysisPanel),
  { loading: PanelLoader }
);
const FieldInspectionsPanel = dynamic(
  () => import("@/components/FieldInspectionsPanel").then((m) => m.FieldInspectionsPanel),
  { loading: PanelLoader }
);
const AnalyticsPanel = dynamic(
  () => import("@/components/AnalyticsPanel").then((m) => m.AnalyticsPanel),
  { loading: PanelLoader }
);
const SettingsPanel = dynamic(
  () => import("@/components/SettingsPanel").then((m) => m.SettingsPanel),
  { loading: PanelLoader }
);
const AuthModal = dynamic(
  () => import("@/components/AuthModal").then((m) => m.AuthModal),
  { ssr: false }
);
const ReportModal = dynamic(
  () => import("@/components/ReportModal").then((m) => m.ReportModal),
  { ssr: false }
);
const VerifyIncidentModal = dynamic(
  () => import("@/components/VerifyIncidentModal").then((m) => m.VerifyIncidentModal),
  { ssr: false }
);
const WelcomeGuideModal = dynamic(
  () => import("@/components/WelcomeGuideModal").then((m) => m.WelcomeGuideModal),
  { ssr: false }
);

export default function HomePage() {
  const [activeSection, setActiveSection] = useState<NavSectionId>("map");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [roads, setRoads] = useState<RoadFeatureCollection | null>(null);
  const [assets, setAssets] = useState<AssetFeatureCollection | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [reports, setReports] = useState<Report[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [reportCoords, setReportCoords] = useState<{ lat: number; lng: number }>({
    lat: 18.5987,
    lng: 73.7604,
  });
  const [verifyTarget, setVerifyTarget] = useState<Incident | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const canVerify =
    currentUser?.role === "ADMIN" || currentUser?.role === "FIELD_WORKER";

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 6000);
  };

  const loadDynamicData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, ov, inc, rep] = await Promise.all([
        fetchHealth(),
        fetchOverview(),
        fetchIncidents(),
        fetchReports(),
      ]);
      setHealth(h);
      setOverview(ov);
      setIncidents(inc.items);
      setReports(rep.items);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to FloodLens AI backend API."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const loadGeoData = useCallback(async () => {
    try {
      const [rd, as] = await Promise.all([fetchRoads({ limit: 3500 }), fetchAssets()]);
      setRoads(rd);
      setAssets(as);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load Wakad geospatial layers."
      );
    }
  }, []);

  const loadAllData = useCallback(async () => {
    await Promise.all([loadDynamicData(), loadGeoData()]);
  }, [loadDynamicData, loadGeoData]);

  useEffect(() => {
    const token = getStoredToken();
    if (token) {
      fetchMe()
        .then(setCurrentUser)
        .catch(() => clearStoredToken());
    }
    if (typeof window !== "undefined") {
      const seen = window.localStorage.getItem("floodlens_seen_welcome_v1");
      if (!seen) {
        setGuideOpen(true);
      }
    }
    loadAllData();
  }, [loadAllData]);

  const handleCloseGuide = () => {
    setGuideOpen(false);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("floodlens_seen_welcome_v1", "1");
    }
  };

  const handleOpenReportAt = (lat: number, lng: number) => {
    setReportCoords({ lat, lng });
    setReportModalOpen(true);
  };

  const handleReportSubmitted = async (created: Report) => {
    setReportModalOpen(false);
    showToast(`Report submitted: Tracking ID ${created.tracking_code}`);
    await loadDynamicData();
  };

  const handleIncidentVerified = async (updated: Incident) => {
    showToast(
      `Incident ${updated.incident_code} updated to ${updated.verification_status}`
    );
    await loadAllData();
  };

  const handleLogout = () => {
    clearStoredToken();
    setCurrentUser(null);
    showToast("Signed out.");
  };

  return (
    <div className="flex min-h-screen bg-[#f8fafc]">
      <Sidebar
        activeSection={activeSection}
        onSelect={setActiveSection}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Municipal Command Bar */}
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-neutral-200 bg-white px-4 sm:px-6 gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <div className="text-sm font-bold text-black truncate">
                Wakad Urban Flood Impact Intelligence
              </div>
              <div className="text-[11px] text-neutral-500 hidden sm:block truncate">
                Pimpri-Chinchwad Municipal Corporation (PCMC) Decision-Support Prototype
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {health ? (
              <span className="hidden xl:inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-medium text-emerald-800">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                API &amp; DB Connected ({health.datasets.road_segments} roads)
              </span>
            ) : (
              <span className="hidden xl:inline-flex items-center gap-1.5 rounded-full bg-rose-50 border border-rose-200 px-3 py-1 text-xs font-medium text-rose-800">
                <AlertCircle className="h-3.5 w-3.5" />
                Backend Disconnected
              </span>
            )}

            <button
              type="button"
              onClick={() => setGuideOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
            >
              <HelpCircle className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Quick Guide</span>
            </button>

            <button
              type="button"
              onClick={loadAllData}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              <span className="hidden sm:inline">Refresh</span>
            </button>

            {currentUser ? (
              <div className="flex items-center gap-2 rounded-lg border border-neutral-200 bg-neutral-50 px-2.5 py-1">
                <Shield className="h-3.5 w-3.5 text-blue-600" />
                <div className="text-xs leading-tight hidden sm:block">
                  <div className="font-semibold text-black">{currentUser.full_name}</div>
                  <div className="text-[10px] font-bold uppercase text-blue-700">
                    {currentUser.role}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="rounded p-1 text-neutral-500 hover:bg-neutral-200 hover:text-black"
                  title="Sign out"
                  aria-label="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 transition-colors"
              >
                <LogIn className="h-3.5 w-3.5 text-white" />
                Sign In
              </button>
            )}
          </div>
        </header>

        {error && (
          <div className="bg-rose-50 border-b border-rose-200 px-6 py-2.5 text-xs text-rose-800 flex items-center justify-between">
            <span>
              <strong>Backend Connection Error:</strong> {error}
            </span>
            <button
              type="button"
              onClick={loadAllData}
              className="font-semibold underline hover:no-underline"
            >
              Retry
            </button>
          </div>
        )}

        {toast && (
          <div className="bg-emerald-600 px-6 py-2.5 text-xs font-semibold text-white flex items-center justify-between">
            <span>{toast}</span>
            <button type="button" onClick={() => setToast(null)} className="underline">
              Dismiss
            </button>
          </div>
        )}

        {/* Active View Content */}
        <main className="flex-1 min-w-0">
          <ErrorBoundary>
            {activeSection === "overview" && (
              <OverviewPanel
                stats={overview}
                health={health}
                incidents={incidents}
                loading={loading}
                onOpenMap={() => setActiveSection("map")}
                onOpenReportModal={() => handleOpenReportAt(18.5987, 73.7604)}
                onOpenGuide={() => setGuideOpen(true)}
                onNavigate={setActiveSection}
              />
            )}

            {activeSection === "map" && (
              <WakadMap
                roads={roads}
                assets={assets}
                incidents={incidents}
                loading={loading}
                canVerify={canVerify}
                onStartReportAt={handleOpenReportAt}
                onVerifyIncident={(inc) => setVerifyTarget(inc)}
              />
            )}

            {activeSection === "reports" && (
              <ReportsTable
                reports={reports}
                currentUser={currentUser}
                onOpenReportModal={() => handleOpenReportAt(18.5987, 73.7604)}
              />
            )}

            {activeSection === "incidents" && (
              <IncidentsTable
                incidents={incidents}
                canVerify={canVerify}
                onSelectVerify={(inc) => setVerifyTarget(inc)}
              />
            )}

            {activeSection === "ai" && (
              <AiIntelligencePanel reports={reports} canVerify={canVerify} />
            )}

            {activeSection === "assets" && <CriticalAssetsPanel />}

            {activeSection === "routes" && (
              <RouteAnalysisPanel assets={assets} incidents={incidents} />
            )}

            {activeSection === "inspections" && (
              <FieldInspectionsPanel
                currentUser={currentUser}
                incidents={incidents}
                onRefreshAll={loadAllData}
              />
            )}

            {activeSection === "analytics" && <AnalyticsPanel />}

            {activeSection === "settings" && (
              <SettingsPanel
                currentUser={currentUser}
                health={health}
                overview={overview}
              />
            )}
          </ErrorBoundary>
        </main>
      </div>

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={(user) => {
          setCurrentUser(user);
          showToast(`Signed in as ${user.full_name} (${user.role})`);
        }}
      />

      <ReportModal
        key={`${reportCoords.lat}-${reportCoords.lng}-${reportModalOpen}`}
        open={reportModalOpen}
        initialLat={reportCoords.lat}
        initialLng={reportCoords.lng}
        onClose={() => setReportModalOpen(false)}
        onSubmitted={handleReportSubmitted}
      />

      <VerifyIncidentModal
        key={verifyTarget?.id || "none"}
        incident={verifyTarget}
        onClose={() => setVerifyTarget(null)}
        onVerified={handleIncidentVerified}
      />

      <WelcomeGuideModal
        open={guideOpen}
        onClose={handleCloseGuide}
        onNavigate={setActiveSection}
        onOpenReportModal={() => handleOpenReportAt(18.5987, 73.7604)}
      />
    </div>
  );
}
