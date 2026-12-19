"use client";

import { useState } from "react";
import { CheckCircle2, Loader2, ShieldCheck, X } from "lucide-react";
import { verifyIncident } from "@/lib/api";
import type { Incident, IncidentVerifyPayload } from "@/types/floodlens";

interface VerifyIncidentModalProps {
  incident: Incident | null;
  onClose: () => void;
  onVerified: (updated: Incident) => void;
}

export function VerifyIncidentModal({
  incident,
  onClose,
  onVerified,
}: VerifyIncidentModalProps) {
  const [status, setStatus] = useState<IncidentVerifyPayload["verification_status"]>("VERIFIED");
  const [severity, setSeverity] = useState(incident?.severity || "SIGNIFICANT");
  const [priority, setPriority] = useState(incident?.priority_level || "MEDIUM");
  const [roadAccess, setRoadAccess] = useState<
    NonNullable<IncidentVerifyPayload["road_accessibility_status"]>
  >("RESTRICTED");
  const [notes, setNotes] = useState(incident?.verification_notes || "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!incident) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const updated = await verifyIncident(incident.id, {
        verification_status: status,
        severity,
        priority_level: priority,
        road_accessibility_status: incident.road_segment_id ? roadAccess : undefined,
        verification_notes: notes.trim() || undefined,
      });
      onVerified(updated);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/45 backdrop-blur-[1px] p-4">
      <div className="w-full max-w-md rounded-2xl bg-white shadow-xl border border-neutral-200 overflow-hidden">
        <div className="flex items-center justify-between bg-white border-b border-neutral-200 px-5 py-4 text-black">
          <div className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600 text-white">
              <ShieldCheck className="h-3.5 w-3.5" />
            </span>
            <h2 className="text-sm font-bold text-black">
              Verify Incident · {incident.incident_code}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-neutral-500 hover:bg-neutral-100 hover:text-black"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-800">
              {error}
            </div>
          )}

          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs">
            <div className="font-semibold text-slate-900">{incident.title}</div>
            <div className="text-slate-500 mt-0.5">
              Snapped road: {incident.road_name || "Unsnapped"}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Verification Decision
            </label>
            <select
              value={status}
              onChange={(e) =>
                setStatus(e.target.value as IncidentVerifyPayload["verification_status"])
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
            >
              <option value="VERIFIED">VERIFIED — Confirmed on field / evidence</option>
              <option value="RESOLVED">RESOLVED — Water cleared / normal flow</option>
              <option value="STALE">STALE — Observation outdated</option>
              <option value="REJECTED">REJECTED — Invalid / non-flood</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Confirmed Severity
              </label>
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
              >
                <option value="NO_WATERLOGGING">NO_WATERLOGGING</option>
                <option value="MINOR">MINOR</option>
                <option value="SIGNIFICANT">SIGNIFICANT</option>
                <option value="SEVERE">SEVERE</option>
                <option value="UNKNOWN">UNKNOWN</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Priority Level
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
              >
                <option value="LOW">LOW</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="UNKNOWN">UNKNOWN</option>
              </select>
            </div>
          </div>

          {incident.road_segment_id && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Linked Road Accessibility Status
              </label>
              <select
                value={roadAccess}
                onChange={(e) =>
                  setRoadAccess(
                    e.target.value as NonNullable<
                      IncidentVerifyPayload["road_accessibility_status"]
                    >
                  )
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
              >
                <option value="OPEN">OPEN — Passable</option>
                <option value="CAUTION">CAUTION — Slow / partial water</option>
                <option value="RESTRICTED">RESTRICTED — Heavy vehicles / partial closure</option>
                <option value="CLOSED">CLOSED — Road impassable</option>
                <option value="UNKNOWN">UNKNOWN — Insufficient field check</option>
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Verification / Inspector Notes
            </label>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Field observations, drainage status, traffic diversion details..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5" />
              )}
              Save Verification
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
