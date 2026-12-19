"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  CopyCheck,
  Cpu,
  Info,
  Loader2,
  Sparkles,
} from "lucide-react";
import {
  classifyImageFile,
  classifyReportMedia,
  detectDuplicateReports,
  fetchAiModelInfo,
  resolveMediaUrl,
  reviewAiPrediction,
} from "@/lib/api";
import type {
  AiClassificationResult,
  AiModelInfo,
  DuplicateDetectResponse,
  Report,
} from "@/types/floodlens";

interface AiIntelligencePanelProps {
  reports: Report[];
  canVerify: boolean;
}

export function AiIntelligencePanel({
  reports,
  canVerify,
}: AiIntelligencePanelProps) {
  const [modelInfo, setModelInfo] = useState<AiModelInfo | null>(null);
  const [selectedMediaId, setSelectedMediaId] = useState<string>("");
  const [classification, setClassification] = useState<AiClassificationResult | null>(null);
  const [classifying, setClassifying] = useState(false);

  const [selectedReportId, setSelectedReportId] = useState<string>("");
  const [duplicates, setDuplicates] = useState<DuplicateDetectResponse | null>(null);
  const [detecting, setDetecting] = useState(false);

  const [reviewMessage, setReviewMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reportsWithMedia = reports.filter((r) => r.media_items && r.media_items.length > 0);

  const loadInfo = () => {
    fetchAiModelInfo()
      .then(setModelInfo)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load AI info."));
  };

  useEffect(() => {
    loadInfo();
  }, []);

  const handleUploadClassify = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setClassifying(true);
    setError(null);
    setReviewMessage(null);
    try {
      const res = await classifyImageFile(file);
      setClassification(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Image classification failed.");
    } finally {
      setClassifying(false);
    }
  };

  const handleClassifyMedia = async () => {
    if (!selectedMediaId) return;
    setClassifying(true);
    setError(null);
    setReviewMessage(null);
    try {
      const res = await classifyReportMedia(selectedMediaId);
      setClassification(res);
      loadInfo();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Media classification failed.");
    } finally {
      setClassifying(false);
    }
  };

  const handleHumanVerify = async (label: string) => {
    if (!classification?.prediction_id) return;
    try {
      await reviewAiPrediction(classification.prediction_id, label);
      setClassification({ ...classification, human_verified_label: label });
      setReviewMessage(`Saved human verification: ${label}`);
      loadInfo();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Human review failed.");
    }
  };

  const handleDetectDuplicates = async () => {
    if (!selectedReportId) return;
    setDetecting(true);
    setError(null);
    try {
      const res = await detectDuplicateReports(selectedReportId);
      setDuplicates(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Duplicate detection failed.");
    } finally {
      setDetecting(false);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
          <Cpu className="h-5 w-5 text-blue-600" />
          AI Evidence Intelligence &amp; Duplicate Detection
        </h1>
        <p className="text-xs text-slate-600">
          Computer-vision surface waterlogging classification with model version tracking,
          human-in-the-loop verification, and 5-signal duplicate report detection.
        </p>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      {/* Model Governance Card */}
      <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Active Computer Vision Pipeline
            </div>
            <div className="text-base font-semibold text-slate-900 mt-0.5">
              {modelInfo?.model_name || "Loading..."}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-mono font-semibold text-slate-700">
              {modelInfo?.model_version || "—"}
            </span>
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                modelInfo?.is_finetuned_on_labelled_dataset
                  ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                  : "bg-amber-50 text-amber-800 border border-amber-200"
              }`}
            >
              {modelInfo?.is_finetuned_on_labelled_dataset
                ? "Fine-Tuned Dataset Model"
                : "Uncalibrated Baseline (No Labelled Dataset Yet)"}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-slate-500">Stored Predictions</div>
            <div className="text-xl font-bold text-slate-900 mt-1">
              {modelInfo?.live_telemetry.total_predictions_stored ?? 0}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-slate-500">Human-Reviewed Predictions</div>
            <div className="text-xl font-bold text-slate-900 mt-1">
              {modelInfo?.live_telemetry.human_reviewed_predictions ?? 0}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-slate-500">Human–Model Agreement</div>
            <div className="text-xl font-bold text-slate-900 mt-1">
              {modelInfo?.live_telemetry.human_model_agreement_rate !== null &&
              modelInfo?.live_telemetry.human_model_agreement_rate !== undefined
                ? `${(modelInfo.live_telemetry.human_model_agreement_rate * 100).toFixed(1)}%`
                : "INSUFFICIENT REVIEWS"}
            </div>
          </div>
        </div>

        <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 flex items-start gap-2 text-xs text-amber-900">
          <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
          <span>
            <strong>Important Guardrail:</strong>{" "}
            {modelInfo?.depth_disclaimer ||
              "Visual classification estimates surface waterlogging appearance only; it is never an exact measurement of water depth."}
          </span>
        </div>
      </div>

      {/* Two-Column Interactive Workbenches */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Image Classification Workbench */}
        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-blue-600" />
            AI Image Classification Pipeline
          </h2>

          <div className="space-y-3">
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-medium text-slate-700 hover:bg-slate-100">
              <Camera className="h-4 w-4 text-blue-600" />
              <span>Upload a street photo to run preprocessing + inference</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleUploadClassify}
                className="hidden"
              />
            </label>

            {reportsWithMedia.length > 0 && (
              <div className="flex gap-2 min-w-0">
                <select
                  value={selectedMediaId}
                  onChange={(e) => setSelectedMediaId(e.target.value)}
                  className="flex-1 min-w-0 truncate rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
                >
                  <option value="">Or classify an existing report photo...</option>
                  {reportsWithMedia.map((r) => (
                    <option key={r.media_items[0].id} value={r.media_items[0].id}>
                      {r.tracking_code} — {r.title}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={!selectedMediaId || classifying}
                  onClick={handleClassifyMedia}
                  className="shrink-0 rounded-lg bg-black px-3.5 py-2 text-xs font-semibold text-white hover:bg-neutral-800 disabled:opacity-50"
                >
                  Analyze
                </button>
              </div>
            )}
          </div>

          {classifying && (
            <div className="flex items-center gap-2 text-xs text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
              Running preprocessing &amp; visual classification...
            </div>
          )}

          {classification && (
            <div className="space-y-3 border-t border-slate-100 pt-4 text-xs">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div>
                  <div className="text-[11px] uppercase text-slate-500">Predicted Category</div>
                  <div className="text-base font-semibold text-slate-900">
                    {classification.predicted_label}
                  </div>
                </div>
                <span className="rounded-full bg-blue-50 border border-blue-200 px-3 py-1 font-mono font-semibold text-blue-800">
                  Confidence: {(classification.confidence_score * 100).toFixed(1)}%
                </span>
              </div>

              <div className="space-y-1.5">
                {Object.entries(classification.class_probabilities).map(([cat, prob]) => (
                  <div key={cat} className="space-y-0.5">
                    <div className="flex justify-between text-[11px] text-slate-600">
                      <span>{cat}</span>
                      <span className="font-mono">{(prob * 100).toFixed(1)}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className="h-full bg-blue-600 rounded-full"
                        style={{ width: `${Math.round(prob * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-[11px] text-slate-600 grid grid-cols-2 gap-1.5">
                <div>
                  Usable:{" "}
                  <strong>{String(classification.preprocessing_summary.usable)}</strong>
                </div>
                <div>
                  Brightness:{" "}
                  <strong>{String(classification.preprocessing_summary.mean_brightness)}</strong>
                </div>
                <div>
                  Sharpness:{" "}
                  <strong>
                    {String(classification.preprocessing_summary.sharpness_laplacian_var)}
                  </strong>
                </div>
                <div>
                  Sheen Ratio:{" "}
                  <strong>{String(classification.preprocessing_summary.specular_sheen_ratio)}</strong>
                </div>
              </div>

              {classification.prediction_id && canVerify && (
                <div className="pt-2 border-t border-slate-100 space-y-2">
                  <div className="font-semibold text-slate-700">
                    Human Verification (Field Worker / Admin)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.keys(classification.class_probabilities).map((cat) => (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => handleHumanVerify(cat)}
                        className={`rounded-md px-2 py-1 text-[10px] font-semibold border ${
                          classification.human_verified_label === cat
                            ? "bg-emerald-600 text-white border-emerald-600"
                            : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                        }`}
                      >
                        {cat.replace(/_VISIBLE_WATERLOGGING|_OR_UNUSABLE/g, "")}
                      </button>
                    ))}
                  </div>
                  {reviewMessage && (
                    <div className="flex items-center gap-1 text-emerald-700 font-medium">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {reviewMessage}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Duplicate Report Detection Workbench */}
        <div className="rounded-xl bg-white border border-slate-200 shadow-xs p-5 space-y-4 min-w-0 overflow-hidden">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <CopyCheck className="h-4 w-4 text-blue-600" />
            Duplicate Report Detection (5-Signal Review)
          </h2>

          <div className="flex gap-2 min-w-0">
            <select
              value={selectedReportId}
              onChange={(e) => setSelectedReportId(e.target.value)}
              className="flex-1 min-w-0 truncate rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900"
            >
              <option value="">Select a submitted report to scan for duplicates...</option>
              {reports.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.tracking_code} — {r.title}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!selectedReportId || detecting}
              onClick={handleDetectDuplicates}
              className="shrink-0 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {detecting ? "Scanning..." : "Scan"}
            </button>
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 flex items-start gap-2 text-[11px] text-slate-600">
            <Info className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
            <span>
              Evaluates GPS proximity, observation timestamps, 64-bit perceptual image hash
              (dHash), RGB histogram similarity, and TF-IDF text similarity. Suggestions
              always require human review.
            </span>
          </div>

          {duplicates && (
            <div className="space-y-2.5">
              {duplicates.suggestions.length === 0 ? (
                <div className="rounded-lg border border-dashed border-slate-300 p-5 text-center text-xs text-slate-500">
                  No candidate duplicates found within{" "}
                  {duplicates.candidates_evaluated_window_meters} m /{" "}
                  {duplicates.candidates_evaluated_window_hours} h.
                </div>
              ) : (
                duplicates.suggestions.map((cand) => (
                  <div
                    key={cand.report_id}
                    className="rounded-lg border border-slate-200 p-3 text-xs space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-slate-800">
                        {cand.tracking_code} · {cand.title}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          cand.match_strength === "HIGH"
                            ? "bg-rose-100 text-rose-800"
                            : cand.match_strength === "MODERATE"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {cand.match_strength} ({(cand.duplicate_score * 100).toFixed(0)}%)
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-600 flex flex-wrap gap-3">
                      <span>GPS: {cand.gps_distance_meters} m</span>
                      <span>Time Δ: {cand.time_delta_minutes} min</span>
                      <span>Text: {(cand.text_similarity * 100).toFixed(0)}%</span>
                      {cand.phash_similarity !== null && (
                        <span>pHash: {(cand.phash_similarity * 100).toFixed(0)}%</span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {cand.reasons.join(" · ")}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {reportsWithMedia.length > 0 && (
            <div className="pt-2 border-t border-slate-100 flex items-center gap-2 overflow-x-auto">
              {reportsWithMedia.slice(0, 4).map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => setSelectedMediaId(r.media_items[0].id)}
                  className="shrink-0 rounded-lg border border-slate-200 p-1 hover:border-blue-400"
                  title={`Select ${r.tracking_code} photo`}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={resolveMediaUrl(r.media_items[0].url)}
                    alt={r.title}
                    className="h-12 w-16 rounded object-cover"
                  />
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
