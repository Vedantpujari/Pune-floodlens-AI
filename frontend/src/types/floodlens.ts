export interface GeoJSONGeometry {
  type: "LineString" | "Point";
  coordinates: number[] | number[][];
}

export interface RoadProperties {
  id: string;
  osm_way_id: number;
  name: string | null;
  highway_type: string;
  surface: string | null;
  lanes: number | null;
  oneway: boolean;
  maxspeed: string | null;
  length_meters: number | null;
  accessibility_status: string;
  data_source: string;
  source_updated_at: string | null;
}

export interface RoadFeature {
  type: "Feature";
  geometry: {
    type: "LineString";
    coordinates: [number, number][];
  };
  properties: RoadProperties;
}

export interface FeatureCollectionMetadata {
  source: string;
  attribution: string;
  last_updated: string | null;
  total_count: number;
  returned_count: number;
}

export interface RoadFeatureCollection {
  type: "FeatureCollection";
  metadata: FeatureCollectionMetadata;
  features: RoadFeature[];
}

export interface AssetProperties {
  id: string;
  osm_id: number | null;
  osm_type: string | null;
  name: string;
  category: string;
  address: string | null;
  exposure_status: string;
  data_source: string;
  source_updated_at: string | null;
}

export interface AssetFeature {
  type: "Feature";
  geometry: {
    type: "Point";
    coordinates: [number, number];
  };
  properties: AssetProperties;
}

export interface AssetFeatureCollection {
  type: "FeatureCollection";
  metadata: FeatureCollectionMetadata;
  features: AssetFeature[];
}

export interface Incident {
  id: string;
  incident_code: string;
  title: string;
  description: string | null;
  severity: string;
  verification_status: string;
  priority_level: string;
  latitude: number;
  longitude: number;
  locality: string;
  road_segment_id: string | null;
  road_name: string | null;
  report_count: number;
  first_observed_at: string;
  last_observed_at: string;
  verified_at: string | null;
  verified_by_id: string | null;
  verification_notes: string | null;
  data_source: string;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export type UserRole = "ADMIN" | "FIELD_WORKER" | "CITIZEN";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface ReportMedia {
  id: string;
  report_id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  width: number | null;
  height: number | null;
  exif_stripped: boolean;
  url: string;
  created_at: string;
}

export interface IncidentVerifyPayload {
  verification_status: "VERIFIED" | "RESOLVED" | "STALE" | "REJECTED";
  severity?: string;
  priority_level?: string;
  road_accessibility_status?: "OPEN" | "CAUTION" | "RESTRICTED" | "CLOSED" | "UNKNOWN";
  verification_notes?: string;
}

export interface Report {
  id: string;
  tracking_code: string;
  title: string;
  description: string | null;
  reported_severity: string;
  latitude: number;
  longitude: number;
  locality: string;
  road_segment_id: string | null;
  incident_id: string | null;
  user_id: string | null;
  observed_at: string;
  verification_status: string;
  reporter_label: string | null;
  data_source: string;
  is_demo: boolean;
  created_at: string;
  media_items: ReportMedia[];
}

export interface ReportCreatePayload {
  title: string;
  description?: string;
  reported_severity: "MINOR" | "SIGNIFICANT" | "SEVERE" | "UNKNOWN";
  latitude: number;
  longitude: number;
  locality?: string;
  observed_at?: string;
  reporter_label?: string;
  is_demo?: boolean;
}

export interface OverviewStats {
  total_reports: number;
  total_incidents: number;
  verified_incidents: number;
  pending_verification: number;
  high_priority_incidents: number;
  restricted_roads: number;
  total_road_segments: number;
  total_assets: number;
  rainfall_status: string;
  data_sources: {
    name: string;
    status: string;
    last_updated: string | null;
  }[];
}

export interface AiClassificationResult {
  prediction_id: string | null;
  report_id: string | null;
  media_id: string | null;
  model_name: string;
  model_version: string;
  is_finetuned: boolean;
  predicted_category: string;
  predicted_label: string;
  confidence_score: number;
  class_probabilities: Record<string, number>;
  preprocessing_summary: Record<string, unknown>;
  human_verified_label: string | null;
  disclaimer: string;
}

export interface DuplicateCandidate {
  report_id: string;
  tracking_code: string;
  incident_id: string | null;
  title: string;
  reported_severity: string;
  verification_status: string;
  observed_at: string;
  duplicate_score: number;
  match_strength: "HIGH" | "MODERATE" | "LOW";
  gps_distance_meters: number;
  time_delta_minutes: number;
  phash_similarity: number | null;
  image_histogram_similarity: number | null;
  text_similarity: number;
  reasons: string[];
}

export interface DuplicateDetectResponse {
  target_report_id: string | null;
  candidates_evaluated_window_meters: number;
  candidates_evaluated_window_hours: number;
  requires_human_review: boolean;
  policy_note: string;
  suggestions: DuplicateCandidate[];
}

export interface AiModelInfo {
  model_name: string;
  model_version: string;
  is_finetuned_on_labelled_dataset: boolean;
  supported_categories: { code: string; label: string }[];
  depth_disclaimer: string;
  live_telemetry: {
    total_predictions_stored: number;
    human_reviewed_predictions: number;
    human_model_agreement_rate: number | null;
  };
  offline_evaluation: Record<string, unknown> | null;
  evaluation_status: string;
}

export interface RiskAssessmentItem {
  id: string;
  road_segment_id: string;
  road_name: string | null;
  highway_type: string | null;
  accessibility_status: string | null;
  incident_id: string | null;
  risk_score: number | null;
  priority_category: string;
  evidence_quality: string;
  contributing_factors: Record<string, Record<string, unknown>>;
  model_version: string;
  last_observation_at: string | null;
  disclaimer: string;
  created_at: string;
}

export interface AssetExposureItem {
  id: string;
  asset_id: string;
  asset_name: string;
  asset_category: string;
  latitude: number;
  longitude: number;
  exposure_category: "PHYSICALLY_AFFECTED" | "ACCESS_AT_RISK" | "INSUFFICIENT_INFO" | string;
  distance_to_incident_meters: number | null;
  affected_access_roads_count: number;
  explanation: {
    reason?: string;
    nearest_road_name?: string | null;
    nearest_road_status?: string;
    affected_access_road_names?: string[];
  };
  assessed_at: string;
}

export interface RouteOptionItem {
  strategy: string;
  label: string;
  passable: boolean;
  distance_meters: number;
  estimated_minutes: number;
  warnings: string[];
  road_names: string[];
  geometry: {
    type: "LineString";
    coordinates: [number, number][];
  };
}

export interface RouteAnalyzeResponse {
  origin: { latitude: number; longitude: number };
  destination: { latitude: number; longitude: number };
  closed_segments_excluded: number;
  safety_disclaimer: string;
  routes: RouteOptionItem[];
}

export interface InspectionItem {
  id: string;
  inspection_code: string;
  incident_id: string;
  incident_code: string | null;
  incident_title: string | null;
  incident_latitude: number | null;
  incident_longitude: number | null;
  road_segment_id: string | null;
  road_name: string | null;
  assigned_to_id: string | null;
  assigned_to_name: string | null;
  assigned_by_id: string | null;
  status: "ASSIGNED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED" | string;
  priority: string;
  inspection_notes: string | null;
  outcome_verification_status: string | null;
  outcome_road_accessibility: string | null;
  evidence_url: string | null;
  assigned_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface WeeklyAnalytics {
  series: {
    week: string;
    incidents: number;
    verified: number;
    reports: number;
  }[];
  verification_turnaround: {
    verified_count: number;
    avg_minutes: number | null;
    median_minutes: number | null;
  };
  inspections_summary: {
    total: number;
    completed: number;
    in_progress: number;
    assigned: number;
  };
}

export interface HotspotAnalytics {
  hotspots: {
    location: string;
    road_segment_id: string | null;
    incident_count: number;
    report_count: number;
    severe_count: number;
    verified_count: number;
  }[];
  road_accessibility_distribution: { status: string; count: number }[];
  asset_exposure_distribution: { status: string; count: number }[];
  subward_boundary_status: string;
}

export interface AuditLogItem {
  id: string;
  actor_id: string | null;
  actor_email: string | null;
  actor_role: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  timestamp: string;
  database: {
    connected: boolean;
    dialect: string;
    postgis_mode: boolean;
  };
  datasets: {
    road_segments: number;
    assets: number;
    incidents: number;
    reports: number;
  };
}
