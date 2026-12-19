"use client";

import { useState } from "react";
import { Camera, Crosshair, Loader2, MapPin, Send, Shield, Sparkles, X } from "lucide-react";
import { submitReport, uploadReportMedia } from "@/lib/api";
import type { Report, ReportCreatePayload } from "@/types/floodlens";

interface ReportModalProps {
  open: boolean;
  initialLat: number;
  initialLng: number;
  onClose: () => void;
  onSubmitted: (report: Report) => void;
}

function defaultLocalDateTime(): string {
  const now = new Date();
  const offsetMs = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offsetMs).toISOString().slice(0, 16);
}

export function ReportModal({
  open,
  initialLat,
  initialLng,
  onClose,
  onSubmitted,
}: ReportModalProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState<ReportCreatePayload["reported_severity"]>("SIGNIFICANT");
  const [latitude, setLatitude] = useState(initialLat);
  const [longitude, setLongitude] = useState(initialLng);
  const [observedLocal, setObservedLocal] = useState(defaultLocalDateTime);
  const [reporterLabel, setReporterLabel] = useState("");
  const [isDemo, setIsDemo] = useState(false);
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [locating, setLocating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError("Browser geolocation is not supported on this device.");
      return;
    }
    setLocating(true);
    setError(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(Number(pos.coords.latitude.toFixed(6)));
        setLongitude(Number(pos.coords.longitude.toFixed(6)));
        setLocating(false);
      },
      (err) => {
        setError(`Geolocation error: ${err.message}`);
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const handlePhotoChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] || null;
    if (!file) {
      setPhotoFile(null);
      setPhotoPreview(null);
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      setError("Selected photo exceeds 8 MB limit.");
      return;
    }
    setError(null);
    setPhotoFile(file);
    setPhotoPreview(URL.createObjectURL(file));
  };

  const handleFillDemoInput = () => {
    setTitle("Knee-deep waterlogging near Wakad Chowk bus stop");
    setDescription(
      "Sample review observation: rainwater accumulating across the left lane slowing buses and two-wheelers. Drainage grate appears partially blocked."
    );
    setSeverity("SIGNIFICANT");
    setLatitude(18.5987);
    setLongitude(73.7604);
    setObservedLocal(defaultLocalDateTime());
    setReporterLabel("Demo Reviewer");
    setIsDemo(true);
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (title.trim().length < 3) {
      setError("Please enter a concise title (at least 3 characters).");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const observedIso = observedLocal
        ? new Date(observedLocal).toISOString()
        : new Date().toISOString();

      const created = await submitReport({
        title: title.trim(),
        description: description.trim() || undefined,
        reported_severity: severity,
        latitude: Number(latitude),
        longitude: Number(longitude),
        locality: "Wakad, Pimpri-Chinchwad",
        observed_at: observedIso,
        reporter_label: reporterLabel.trim() || undefined,
        is_demo: isDemo,
      });

      if (photoFile) {
        const media = await uploadReportMedia(created.id, photoFile);
        created.media_items = [media];
      }

      setTitle("");
      setDescription("");
      setReporterLabel("");
      setPhotoFile(null);
      setPhotoPreview(null);
      onSubmitted(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/45 backdrop-blur-[1px] p-4 overflow-y-auto">
      <div className="w-full max-w-lg rounded-2xl bg-white shadow-xl border border-neutral-200 overflow-hidden my-auto">
        <div className="flex items-center justify-between bg-white border-b border-neutral-200 px-5 py-4 text-black">
          <div className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600 text-white">
              <MapPin className="h-3.5 w-3.5" />
            </span>
            <h2 className="text-sm font-bold text-black">Report Waterlogging Observation</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-neutral-500 hover:bg-neutral-100 hover:text-black"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 max-h-[82vh] overflow-y-auto">
          <div className="flex items-center justify-between gap-2 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-2 text-[11px]">
            <span className="text-blue-900">
              <strong>Testing?</strong> Auto-fill a labeled{" "}
              <span className="rounded bg-purple-100 px-1 py-0.5 font-bold text-purple-800">
                DEMO DATA
              </span>{" "}
              report.
            </span>
            <button
              type="button"
              onClick={handleFillDemoInput}
              className="inline-flex shrink-0 items-center gap-1 rounded-md bg-white border border-blue-200 px-2.5 py-1 font-semibold text-blue-700 hover:bg-blue-100"
            >
              <Sparkles className="h-3 w-3" />
              Fill Sample
            </button>
          </div>

          {error && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-800">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Location Title / Landmark *
            </label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Waterlogging near Datta Mandir Road junction"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Latitude (WGS84)
              </label>
              <input
                type="number"
                step="0.000001"
                value={latitude}
                onChange={(e) => setLatitude(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Longitude (WGS84)
              </label>
              <input
                type="number"
                step="0.000001"
                value={longitude}
                onChange={(e) => setLongitude(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              onClick={handleUseGps}
              disabled={locating}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              {locating ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Crosshair className="h-3.5 w-3.5 text-blue-600" />
              )}
              Use browser GPS location
            </button>

            <div className="flex items-center gap-2">
              <label className="text-xs font-semibold text-slate-700">Observed:</label>
              <input
                type="datetime-local"
                value={observedLocal}
                onChange={(e) => setObservedLocal(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Observed Severity
            </label>
            <select
              value={severity}
              onChange={(e) =>
                setSeverity(e.target.value as ReportCreatePayload["reported_severity"])
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="MINOR">Minor visible waterlogging</option>
              <option value="SIGNIFICANT">Significant visible waterlogging</option>
              <option value="SEVERE">Severe visible waterlogging</option>
              <option value="UNKNOWN">Uncertain / Unknown</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Photograph Evidence (JPEG / PNG / WEBP, max 8 MB)
            </label>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-medium text-slate-700 hover:bg-slate-100">
              <Camera className="h-4 w-4 text-blue-600" />
              <span>{photoFile ? photoFile.name : "Upload or capture street photo"}</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                onChange={handlePhotoChange}
                className="hidden"
              />
            </label>
            {photoPreview && (
              <div className="mt-2 relative rounded-lg overflow-hidden border border-slate-200">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={photoPreview}
                  alt="Selected flood observation preview"
                  className="max-h-44 w-full object-cover"
                />
                <button
                  type="button"
                  onClick={() => {
                    setPhotoFile(null);
                    setPhotoPreview(null);
                  }}
                  className="absolute top-2 right-2 rounded-full bg-slate-900/75 p-1 text-white hover:bg-slate-900"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
            <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-500">
              <Shield className="h-3 w-3 text-emerald-600 shrink-0" />
              Privacy protection: EXIF &amp; embedded GPS tags are automatically stripped on upload.
            </p>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Field Observation Notes
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe lane blockage, drainage overflow, or traffic impact..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Observer Label (Optional)
              </label>
              <input
                type="text"
                value={reporterLabel}
                onChange={(e) => setReporterLabel(e.target.value)}
                placeholder="Citizen / Ward Volunteer"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <label className="flex items-center gap-2 pt-4 text-xs text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={isDemo}
                onChange={(e) => setIsDemo(e.target.checked)}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              <span>Flag as DEMO DATA (simulated test)</span>
            </label>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              Submit Report
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
