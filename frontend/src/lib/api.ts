import type {
  AiClassificationResult,
  AiModelInfo,
  AssetExposureItem,
  AssetFeatureCollection,
  AuditLogItem,
  DuplicateDetectResponse,
  HealthResponse,
  HotspotAnalytics,
  Incident,
  IncidentVerifyPayload,
  InspectionItem,
  OverviewStats,
  Report,
  ReportCreatePayload,
  ReportMedia,
  RiskAssessmentItem,
  RoadFeatureCollection,
  RouteAnalyzeResponse,
  TokenResponse,
  User,
  WeeklyAnalytics,
} from "@/types/floodlens";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api/v1";
const API_ORIGIN = API_BASE.replace(/\/api\/v1\/?$/, "");
const TOKEN_STORAGE_KEY = "floodlens_access_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string): void {
  if (typeof window !== "undefined") {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  }
}

export function clearStoredToken(): void {
  if (typeof window !== "undefined") {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function resolveMediaUrl(relativeUrl: string): string {
  if (relativeUrl.startsWith("http")) return relativeUrl;
  return `${API_ORIGIN}${relativeUrl}`;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...((init?.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers,
  });

  if (!res.ok) {
    let message = res.statusText;
    try {
      const parsed = await res.json();
      message = parsed.detail || JSON.stringify(parsed);
    } catch {
      const text = await res.text();
      if (text) message = text;
    }
    throw new Error(`API ${res.status}: ${message}`);
  }
  return res.json() as Promise<T>;
}

export function registerUser(payload: {
  email: string;
  full_name: string;
  password: string;
}): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginUser(payload: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchMe(): Promise<User> {
  return apiFetch<User>("/auth/me");
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health");
}

export function fetchOverview(): Promise<OverviewStats> {
  return apiFetch<OverviewStats>("/analytics/overview");
}

export function fetchRoads(params?: {
  highway_type?: string;
  limit?: number;
}): Promise<RoadFeatureCollection> {
  const query = new URLSearchParams();
  if (params?.highway_type) query.set("highway_type", params.highway_type);
  query.set("limit", String(params?.limit ?? 3000));
  return apiFetch<RoadFeatureCollection>(`/geo/roads?${query.toString()}`, {
    cache: "default",
  });
}

export function fetchAssets(): Promise<AssetFeatureCollection> {
  return apiFetch<AssetFeatureCollection>("/geo/assets?limit=500", {
    cache: "default",
  });
}

export function fetchIncidents(params?: {
  verification_status?: string;
}): Promise<{ items: Incident[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.verification_status) {
    query.set("verification_status", params.verification_status);
  }
  query.set("limit", "200");
  return apiFetch<{ items: Incident[]; total: number }>(`/incidents?${query.toString()}`);
}

export function verifyIncident(
  incidentId: string,
  payload: IncidentVerifyPayload
): Promise<Incident> {
  return apiFetch<Incident>(`/incidents/${incidentId}/verify`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchReports(params?: {
  mine?: boolean;
  tracking_code?: string;
}): Promise<{ items: Report[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.mine) query.set("mine", "true");
  if (params?.tracking_code) query.set("tracking_code", params.tracking_code);
  query.set("limit", "200");
  return apiFetch<{ items: Report[]; total: number }>(`/reports?${query.toString()}`);
}

export function submitReport(payload: ReportCreatePayload): Promise<Report> {
  return apiFetch<Report>("/reports", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function uploadReportMedia(reportId: string, file: File): Promise<ReportMedia> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<ReportMedia>(`/reports/${reportId}/media`, {
    method: "POST",
    body: form,
  });
}

export function fetchAiModelInfo(): Promise<AiModelInfo> {
  return apiFetch<AiModelInfo>("/ai/model-info");
}

export function classifyImageFile(file: File): Promise<AiClassificationResult> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<AiClassificationResult>("/ai/classify-image", {
    method: "POST",
    body: form,
  });
}

export function classifyReportMedia(mediaId: string): Promise<AiClassificationResult> {
  return apiFetch<AiClassificationResult>(`/ai/classify-image?media_id=${mediaId}`, {
    method: "POST",
  });
}

export function reviewAiPrediction(
  predictionId: string,
  human_verified_label: string,
  notes?: string
): Promise<unknown> {
  return apiFetch(`/ai/predictions/${predictionId}/review`, {
    method: "POST",
    body: JSON.stringify({ human_verified_label, notes }),
  });
}

export function detectDuplicateReports(
  reportId: string
): Promise<DuplicateDetectResponse> {
  return apiFetch<DuplicateDetectResponse>("/ai/detect-duplicates", {
    method: "POST",
    body: JSON.stringify({ report_id: reportId }),
  });
}

export function runRiskAssessment(): Promise<{
  segments_assessed: number;
  assets_assessed: number;
  model_version: string;
  note: string;
}> {
  return apiFetch("/risk/assess", {
    method: "POST",
    body: JSON.stringify({ include_asset_exposure: true }),
  });
}

export function fetchRiskPriorityList(): Promise<RiskAssessmentItem[]> {
  return apiFetch<RiskAssessmentItem[]>("/risk/priority-list?limit=100");
}

export function fetchAssetExposures(): Promise<AssetExposureItem[]> {
  return apiFetch<AssetExposureItem[]>("/geo/asset-exposures");
}

export function analyzeWakadRoutes(payload: {
  origin_lat: number;
  origin_lng: number;
  dest_lat: number;
  dest_lng: number;
  avoid_reported_hazards: boolean;
}): Promise<RouteAnalyzeResponse> {
  return apiFetch<RouteAnalyzeResponse>("/routes/analyze", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchFieldWorkers(): Promise<User[]> {
  return apiFetch<User[]>("/auth/workers");
}

export function fetchInspections(mine = false): Promise<InspectionItem[]> {
  return apiFetch<InspectionItem[]>(`/inspections?mine=${mine ? "true" : "false"}`);
}

export function assignInspection(payload: {
  incident_id: string;
  assigned_to_id?: string;
  priority: string;
  inspection_notes?: string;
}): Promise<InspectionItem> {
  return apiFetch<InspectionItem>("/inspections", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateInspection(
  inspectionId: string,
  payload: {
    status?: string;
    inspection_notes?: string;
    outcome_verification_status?: string;
    outcome_road_accessibility?: string;
  }
): Promise<InspectionItem> {
  return apiFetch<InspectionItem>(`/inspections/${inspectionId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function uploadInspectionEvidence(
  inspectionId: string,
  file: File
): Promise<InspectionItem> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<InspectionItem>(`/inspections/${inspectionId}/evidence`, {
    method: "POST",
    body: form,
  });
}

export function fetchWeeklyAnalytics(): Promise<WeeklyAnalytics> {
  return apiFetch<WeeklyAnalytics>("/analytics/weekly");
}

export function fetchHotspotAnalytics(): Promise<HotspotAnalytics> {
  return apiFetch<HotspotAnalytics>("/analytics/hotspots");
}

export function fetchUsers(): Promise<User[]> {
  return apiFetch<User[]>("/auth/users");
}

export function updateUserRole(
  userId: string,
  payload: { role: "ADMIN" | "FIELD_WORKER" | "CITIZEN"; is_active?: boolean }
): Promise<User> {
  return apiFetch<User>(`/auth/users/${userId}/role`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchAuditLogs(): Promise<AuditLogItem[]> {
  return apiFetch<AuditLogItem[]>("/audit-logs?limit=100");
}
