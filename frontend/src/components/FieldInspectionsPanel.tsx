"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Loader2,
  Lock,
  PlayCircle,
  Plus,
} from "lucide-react";
import {
  assignInspection,
  fetchFieldWorkers,
  fetchInspections,
  resolveMediaUrl,
  updateInspection,
  uploadInspectionEvidence,
} from "@/lib/api";
import type { Incident, InspectionItem, User } from "@/types/floodlens";

interface FieldInspectionsPanelProps {
  currentUser: User | null;
  incidents: Incident[];
  onRefreshAll: () => Promise<void>;
}

export function FieldInspectionsPanel({
  currentUser,
  incidents,
  onRefreshAll,
}: FieldInspectionsPanelProps) {
  const [inspections, setInspections] = useState<InspectionItem[]>([]);
  const [workers, setWorkers] = useState<User[]>([]);
  const [onlyMine, setOnlyMine] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Admin assignment form
  const [incidentId, setIncidentId] = useState("");
  const [assignedToId, setAssignedToId] = useState("");
  const [priority, setPriority] = useState("HIGH");
  const [assignNotes, setAssignNotes] = useState("");
  const [assigning, setAssigning] = useState(false);

  // Active edit form
  const [editing, setEditing] = useState<InspectionItem | null>(null);
  const [editNotes, setEditNotes] = useState("");
  const [outcomeVerify, setOutcomeVerify] = useState("VERIFIED");
  const [outcomeRoad, setOutcomeRoad] = useState("RESTRICTED");
  const [evidenceFile, setEvidenceFile] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);

  const isStaff =
    currentUser?.role === "ADMIN" || currentUser?.role === "FIELD_WORKER";
  const isAdmin = currentUser?.role === "ADMIN";

  const loadTasks = useCallback(async () => {
    if (!isStaff) return;
    setLoading(true);
    setError(null);
    try {
      const [tasks, staff] = await Promise.all([
        fetchInspections(onlyMine),
        fetchFieldWorkers(),
      ]);
      setInspections(tasks);
      setWorkers(staff);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load inspection tasks.");
    } finally {
      setLoading(false);
    }
  }, [isStaff, onlyMine]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  if (!isStaff) {
    return (
      <div className="p-8 max-w-2xl mx-auto">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-xs text-center space-y-3">
          <Lock className="h-8 w-8 text-slate-400 mx-auto" />
          <h2 className="text-lg font-semibold text-slate-900">
            Authorized Field Worker / Admin Access Required
          </h2>
          <p className="text-xs text-slate-600">
            Field inspection assignments, evidence uploads, and incident verification actions
            are restricted to authorized municipal field workers and PCMC administrators.
          </p>
        </div>
      </div>
    );
  }

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!incidentId) return;
    setAssigning(true);
    setError(null);
    try {
      await assignInspection({
        incident_id: incidentId,
        assigned_to_id: assignedToId || undefined,
        priority,
        inspection_notes: assignNotes.trim() || undefined,
      });
      setIncidentId("");
      setAssignNotes("");
      await loadTasks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assignment failed.");
    } finally {
      setAssigning(false);
    }
  };

  const handleStart = async (insp: InspectionItem) => {
    try {
      await updateInspection(insp.id, { status: "IN_PROGRESS" });
      await loadTasks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  };

  const handleCompleteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    setError(null);
    try {
      await updateInspection(editing.id, {
        status: "COMPLETED",
        inspection_notes: editNotes.trim() || undefined,
        outcome_verification_status: outcomeVerify,
        outcome_road_accessibility: editing.road_segment_id ? outcomeRoad : undefined,
      });
      if (evidenceFile) {
        await uploadInspectionEvidence(editing.id, evidenceFile);
      }
      setEditing(null);
      setEvidenceFile(null);
      await loadTasks();
      await onRefreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to complete inspection.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
            <ClipboardCheck className="h-5 w-5 text-blue-600" />
            Field Inspection Management
          </h1>
          <p className="text-xs text-slate-600">
            Assign field inspections, record site observations, upload EXIF-stripped evidence,
            and update road accessibility.
          </p>
        </div>

        <label className="flex items-center gap-2 rounded-lg bg-white border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={onlyMine}
            onChange={(e) => setOnlyMine(e.target.checked)}
          />
          <span>My Assigned Tasks Only</span>
        </label>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      {isAdmin && (
        <form
          onSubmit={handleAssign}
          className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-3"
        >
          <div className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
            <Plus className="h-4 w-4 text-blue-600" />
            Assign New Field Inspection (Admin)
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4 text-xs">
            <select
              required
              value={incidentId}
              onChange={(e) => setIncidentId(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-slate-900"
            >
              <option value="">Select incident...</option>
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.incident_code} — {inc.title}
                </option>
              ))}
            </select>

            <select
              value={assignedToId}
              onChange={(e) => setAssignedToId(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-slate-900"
            >
              <option value="">Unassigned (Open Field Queue)</option>
              {workers.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.full_name} ({w.role})
                </option>
              ))}
            </select>

            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-slate-900"
            >
              <option value="LOW">LOW Priority</option>
              <option value="MEDIUM">MEDIUM Priority</option>
              <option value="HIGH">HIGH Priority</option>
              <option value="CRITICAL">CRITICAL Priority</option>
            </select>

            <button
              type="submit"
              disabled={assigning}
              className="rounded-lg bg-black px-4 py-2 font-semibold text-white hover:bg-neutral-800 disabled:opacity-60"
            >
              {assigning ? "Assigning..." : "Assign Inspection"}
            </button>
          </div>
          <input
            type="text"
            value={assignNotes}
            onChange={(e) => setAssignNotes(e.target.value)}
            placeholder="Dispatch instructions (e.g., check stormwater drain grate and lane passability)"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
          />
        </form>
      )}

      {/* Inspection Completion Form Drawer */}
      {editing && (
        <form
          onSubmit={handleCompleteSubmit}
          className="rounded-xl bg-slate-900 text-white p-5 space-y-4 shadow-md"
        >
          <div className="flex items-center justify-between">
            <div className="text-sm font-semibold">
              Complete Inspection: {editing.inspection_code} — {editing.incident_title}
            </div>
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="text-xs text-slate-300 underline"
            >
              Cancel
            </button>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
            <div>
              <label className="block text-slate-300 mb-1">Verification Outcome</label>
              <select
                value={outcomeVerify}
                onChange={(e) => setOutcomeVerify(e.target.value)}
                className="w-full rounded-lg bg-slate-800 border border-slate-700 px-3 py-2 text-white"
              >
                <option value="VERIFIED">VERIFIED</option>
                <option value="RESOLVED">RESOLVED</option>
                <option value="STALE">STALE</option>
                <option value="REJECTED">REJECTED</option>
              </select>
            </div>

            {editing.road_segment_id && (
              <div>
                <label className="block text-slate-300 mb-1">Road Accessibility Status</label>
                <select
                  value={outcomeRoad}
                  onChange={(e) => setOutcomeRoad(e.target.value)}
                  className="w-full rounded-lg bg-slate-800 border border-slate-700 px-3 py-2 text-white"
                >
                  <option value="OPEN">OPEN</option>
                  <option value="CAUTION">CAUTION</option>
                  <option value="RESTRICTED">RESTRICTED</option>
                  <option value="CLOSED">CLOSED</option>
                  <option value="UNKNOWN">UNKNOWN</option>
                </select>
              </div>
            )}
          </div>

          <textarea
            rows={2}
            value={editNotes}
            onChange={(e) => setEditNotes(e.target.value)}
            placeholder="Field inspection observations..."
            className="w-full rounded-lg bg-slate-800 border border-slate-700 px-3 py-2 text-xs text-white"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-slate-200 hover:bg-slate-700">
              <Camera className="h-4 w-4 text-blue-400" />
              <span>{evidenceFile ? evidenceFile.name : "Attach field evidence photo"}</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setEvidenceFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
            >
              {saving ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="h-4 w-4" />
              )}
              Submit Field Inspection
            </button>
          </div>
        </form>
      )}

      {/* Inspection Tasks Table */}
      <div className="rounded-xl bg-white border border-slate-200 shadow-xs overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-xs text-slate-500">
            Loading inspection tasks...
          </div>
        ) : inspections.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No field inspection tasks recorded yet.
          </div>
        ) : (
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Task Code</th>
                <th className="px-4 py-3">Incident &amp; Road</th>
                <th className="px-4 py-3">Assignee</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Notes &amp; Evidence</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {inspections.map((insp) => (
                <tr key={insp.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-slate-800">
                    {insp.inspection_code}
                    <div className="text-[10px] text-slate-500">{insp.priority}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">
                      {insp.incident_code}: {insp.incident_title}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {insp.road_name || "Unsnapped"} · Assigned{" "}
                      {new Date(insp.assigned_at).toLocaleString()}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    {insp.assigned_to_name || "Open Queue"}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 font-semibold ${
                        insp.status === "COMPLETED"
                          ? "bg-emerald-100 text-emerald-800"
                          : insp.status === "IN_PROGRESS"
                          ? "bg-blue-100 text-blue-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {insp.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600 max-w-xs">
                    <div className="line-clamp-2">{insp.inspection_notes || "—"}</div>
                    {insp.evidence_url && (
                      <a
                        href={resolveMediaUrl(insp.evidence_url)}
                        target="_blank"
                        rel="noreferrer"
                        className="text-blue-700 font-semibold hover:underline mt-1 inline-block"
                      >
                        View Field Photo
                      </a>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    {insp.status === "ASSIGNED" && (
                      <button
                        type="button"
                        onClick={() => handleStart(insp)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <PlayCircle className="h-3.5 w-3.5 text-blue-600" />
                        Start
                      </button>
                    )}
                    {insp.status !== "COMPLETED" && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditing(insp);
                          setEditNotes(insp.inspection_notes || "");
                        }}
                        className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1 font-semibold text-white hover:bg-emerald-700"
                      >
                        Complete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
