"use client";

import {
  Activity,
  AlertTriangle,
  BarChart3,
  Building2,
  ClipboardCheck,
  Cpu,
  Droplets,
  FileWarning,
  LayoutDashboard,
  Map,
  Route,
  Settings,
  X,
} from "lucide-react";

export type NavSectionId =
  | "overview"
  | "map"
  | "reports"
  | "incidents"
  | "assets"
  | "routes"
  | "inspections"
  | "ai"
  | "analytics"
  | "settings";

interface NavItem {
  id: NavSectionId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  phase1Ready: boolean;
  phaseLabel?: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard, phase1Ready: true },
  { id: "map", label: "Live Risk Map", icon: Map, phase1Ready: true },
  { id: "reports", label: "Reports", icon: FileWarning, phase1Ready: true },
  { id: "incidents", label: "Incidents", icon: AlertTriangle, phase1Ready: true },
  { id: "assets", label: "Critical Assets", icon: Building2, phase1Ready: true },
  { id: "routes", label: "Route Analysis", icon: Route, phase1Ready: true },
  { id: "inspections", label: "Field Inspections", icon: ClipboardCheck, phase1Ready: true },
  { id: "ai", label: "AI Intelligence", icon: Cpu, phase1Ready: true },
  { id: "analytics", label: "Analytics", icon: BarChart3, phase1Ready: true },
  { id: "settings", label: "Settings", icon: Settings, phase1Ready: true },
];

interface SidebarProps {
  activeSection: NavSectionId;
  onSelect: (id: NavSectionId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  activeSection,
  onSelect,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 backdrop-blur-[1px] lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col bg-white text-neutral-900 border-r border-neutral-200 transition-transform duration-200 lg:static lg:translate-x-0 ${mobileOpen ? "translate-x-0" : "-translate-x-full"
          }`}
      >
        <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white shadow-xs">
              <Droplets className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-black">
                Pune FloodLens AI
              </div>
              <div className="text-[11px] text-neutral-500">PCMC · Wakad Sector</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-md p-1 text-neutral-500 hover:bg-neutral-100 hover:text-black lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelect(item.id);
                  onCloseMobile();
                }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors ${isActive
                  ? "bg-blue-50 text-blue-700 border border-blue-200 font-semibold"
                  : item.phase1Ready
                    ? "text-neutral-700 hover:bg-neutral-100 hover:text-black border border-transparent"
                    : "text-neutral-400 hover:bg-neutral-50 hover:text-neutral-600 border border-transparent"
                  }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-blue-600" : ""}`} />
                  <span>{item.label}</span>
                </span>
                {!item.phase1Ready && item.phaseLabel && (
                  <span className="rounded bg-neutral-100 px-1.5 py-0.5 text-[10px] font-medium text-neutral-500">
                    {item.phaseLabel}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-neutral-200 bg-neutral-50/70 p-4 text-[11px] text-neutral-600 space-y-1.5">
          <div className="flex items-center gap-1.5 text-black font-semibold">
            <Activity className="h-3.5 w-3.5 text-blue-600" />
            <span>All Platform Modules Active</span>
          </div>
          <p className="leading-relaxed text-neutral-500">
            Decision-support prototype complementing PCMC &amp; IMD. Does not
            replace official emergency warnings.
          </p>
        </div>
      </aside>
    </>
  );
}
