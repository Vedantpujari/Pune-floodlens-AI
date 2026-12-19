"use client";

import { useCallback, useEffect, useState } from "react";
import { Database, History, Settings, Shield, Users } from "lucide-react";
import { fetchAuditLogs, fetchUsers, updateUserRole } from "@/lib/api";
import type { AuditLogItem, HealthResponse, OverviewStats, User } from "@/types/floodlens";

interface SettingsPanelProps {
  currentUser: User | null;
  health: HealthResponse | null;
  overview: OverviewStats | null;
}

export function SettingsPanel({
  currentUser,
  health,
  overview,
}: SettingsPanelProps) {
  const [users, setUsers] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const isAdmin = currentUser?.role === "ADMIN";

  const loadAdminData = useCallback(async () => {
    if (!isAdmin) return;
    setLoading(true);
    setError(null);
    try {
      const [u, logs] = await Promise.all([fetchUsers(), fetchAuditLogs()]);
      setUsers(u);
      setAuditLogs(logs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin governance data.");
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  const handleRoleChange = async (
    userId: string,
    role: "ADMIN" | "FIELD_WORKER" | "CITIZEN",
    isActive: boolean
  ) => {
    setError(null);
    try {
      const updated = await updateUserRole(userId, { role, is_active: isActive });
      setStatusMsg(`Updated ${updated.email} -> ${updated.role} (active=${updated.is_active})`);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Role update failed.");
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
          <Settings className="h-5 w-5 text-blue-600" />
          Platform Settings, Governance &amp; Audit Logs
        </h1>
        <p className="text-xs text-slate-600">
          System diagnostics, open-data source attribution, RBAC user management, and
          immutable audit trail.
        </p>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}
      {statusMsg && (
        <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-xs text-emerald-800">
          {statusMsg}
        </div>
      )}

      {/* System & External Open-Data Sources */}
      <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <Database className="h-4 w-4 text-blue-600" />
          System Telemetry &amp; External Data Governance
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-slate-500">Backend Service</div>
            <div className="font-semibold text-slate-900 mt-1">
              {health?.service || "Pune FloodLens AI"} ({health?.version || "—"})
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-slate-500">Database Engine</div>
            <div className="font-semibold text-slate-900 mt-1">
              {health ? `${health.database.dialect.toUpperCase()}${health.database.postgis_mode ? " + PostGIS" : " (Local Dev)"}` : "—"}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-slate-500">Indexed Wakad OSM Entities</div>
            <div className="font-semibold text-slate-900 mt-1">
              {overview?.total_road_segments ?? 0} roads · {overview?.total_assets ?? 0} assets
            </div>
          </div>
        </div>

        <div className="text-xs text-slate-600 space-y-1 border-t border-slate-100 pt-3">
          <div>
            <strong>OpenStreetMap:</strong> Licensed under ODbL © OpenStreetMap contributors.
          </div>
          <div>
            <strong>IMD / ISRO Bhuvan / PMC / PCMC Feeds:</strong> Marked{" "}
            <code className="bg-slate-100 px-1 py-0.5 rounded">DATA UNAVAILABLE</code> until an
            official authenticated or public open feed is connected and verified.
          </div>
        </div>
      </div>

      {/* Admin RBAC User Management & Audit Logs */}
      {!isAdmin ? (
        <div className="rounded-xl bg-white border border-slate-200 p-6 text-xs text-slate-600 flex items-center gap-2.5">
          <Shield className="h-4 w-4 text-slate-400 shrink-0" />
          <span>
            User role management and audit log review are restricted to accounts with the{" "}
            <strong>ADMIN</strong> role.
          </span>
        </div>
      ) : (
        <>
          <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Users className="h-4 w-4 text-blue-600" />
              User Role Management ({users.length})
            </h2>
            {loading && users.length === 0 ? (
              <div className="text-xs text-slate-500">Loading users...</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Name</th>
                      <th className="px-3 py-2">Email</th>
                      <th className="px-3 py-2">Role</th>
                      <th className="px-3 py-2">Active</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {users.map((u) => (
                      <tr key={u.id}>
                        <td className="px-3 py-2 font-medium text-slate-900">{u.full_name}</td>
                        <td className="px-3 py-2 font-mono text-slate-600">{u.email}</td>
                        <td className="px-3 py-2">
                          <select
                            value={u.role}
                            onChange={(e) =>
                              handleRoleChange(
                                u.id,
                                e.target.value as "ADMIN" | "FIELD_WORKER" | "CITIZEN",
                                u.is_active
                              )
                            }
                            className="rounded border border-slate-300 px-2 py-1 text-xs text-slate-900"
                          >
                            <option value="CITIZEN">CITIZEN</option>
                            <option value="FIELD_WORKER">FIELD_WORKER</option>
                            <option value="ADMIN">ADMIN</option>
                          </select>
                        </td>
                        <td className="px-3 py-2">
                          <input
                            type="checkbox"
                            checked={u.is_active}
                            onChange={(e) =>
                              handleRoleChange(u.id, u.role, e.target.checked)
                            }
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <History className="h-4 w-4 text-blue-600" />
              Immutable System Audit Logs ({auditLogs.length})
            </h2>
            <div className="overflow-x-auto max-h-80 overflow-y-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500 sticky top-0">
                  <tr>
                    <th className="px-3 py-2">Timestamp</th>
                    <th className="px-3 py-2">Actor</th>
                    <th className="px-3 py-2">Action</th>
                    <th className="px-3 py-2">Entity</th>
                    <th className="px-3 py-2">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="px-3 py-2 text-slate-500 whitespace-nowrap">
                        {new Date(log.created_at).toLocaleString()}
                      </td>
                      <td className="px-3 py-2 text-slate-700">
                        {log.actor_email || "Anonymous"}{" "}
                        <span className="text-[10px] text-slate-400">({log.actor_role})</span>
                      </td>
                      <td className="px-3 py-2 font-mono font-semibold text-slate-900">
                        {log.action}
                      </td>
                      <td className="px-3 py-2 text-slate-600">
                        {log.entity_type}
                      </td>
                      <td className="px-3 py-2 font-mono text-[11px] text-slate-500 max-w-xs truncate">
                        {log.details ? JSON.stringify(log.details) : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
