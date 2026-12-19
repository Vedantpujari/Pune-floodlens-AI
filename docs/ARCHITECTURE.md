# Architecture & Engineering Design — Pune FloodLens AI

## 1. Architectural Pattern: Modular Monolith

Pune FloodLens AI is intentionally designed as a **modular monolith** rather than premature microservices:
- **FastAPI Backend (`backend/app/`)**: Clear domain separation (`api/v1/` -> `schemas/` -> `services/` -> `models/` -> `db/`), single transactional database boundary, zero distributed-tracing overhead.
- **Next.js Frontend (`frontend/src/`)**: App Router + TypeScript client components with dynamic client-only Leaflet GIS rendering (`ssr: false`) and Recharts analytics.
- **Database (`PostgreSQL + PostGIS` / `SQLite` dev fallback)**: Dialect-aware `SpatialGeometry` column type stores PostGIS `GEOMETRY(..., 4326)` with `GIST` spatial indexes on PostgreSQL and WKT + indexed bounding boxes on SQLite for frictionless local evaluation.

```mermaid
flowchart LR
  UI["Next.js 15 + React Leaflet + Recharts"] -->|REST / JSON + JWT| API["FastAPI Modular Monolith (/api/v1)"]
  API --> Auth["RBAC + Argon2id + Audit Logs"]
  API --> GIS["OSM Spatial Snap + Risk + Exposure + NetworkX Routing"]
  API --> AI["CV Preprocessing + Classifier + 5-Signal Duplicate Detector"]
  Auth --> DB["PostgreSQL + PostGIS (or SQLite Dev)"]
  GIS --> DB
  AI --> DB
  API --> OBJ["Object Storage (EXIF-Stripped Media)"]
```

---

## 2. End-to-End Operational Flow

1. **Geospatial Foundation (`scripts/fetch_wakad_osm.py`, `scripts/import_osm_to_db.py`)**:
   - Imports **2,461 real Wakad OpenStreetMap road segments** (`road_segments`) and **86 mapped public facilities** (`assets`: hospitals, clinics, schools, police, civic facilities).
   - Preserves ODbL attribution and `source_updated_at` timestamps.
2. **Citizen Observation & Privacy Sanitization (`POST /api/v1/reports`, `POST /api/v1/reports/{id}/media`)**:
   - Snaps submitted coordinates to the nearest Wakad `RoadSegment` within ~150 m using bounding-box prefiltering + Shapely distance.
   - Clusters nearby observations within 75 m and 6 hours into a single `Incident` (`UNVERIFIED` by default), returning a citizen tracking code (`FL-WKD-YYYYMMDD-XXXX`).
   - Validates uploaded images (`JPEG`/`PNG`/`WEBP`, <= 8 MB), strips all EXIF/GPS metadata via Pillow (`exif_stripped=True`), computes SHA-256 + 64-bit perceptual dHash + 48-bin RGB histogram, and writes sanitized bytes to `storage/uploads/`.
3. **AI Evidence Analysis & Duplicate Suggestions (`/api/v1/ai/*`)**:
   - **Image Classifier**: Runs resolution, exposure, contrast, and Laplacian-variance sharpness checks (`UNCERTAIN_OR_UNUSABLE` gate), then runs either configured fine-tuned ONNX weights (`onnxruntime`) or the deterministic baseline CV feature analyzer (`floodlens-cv-baseline-v1.0.0`). Always includes the non-depth-measurement disclaimer and supports human verification (`POST /api/v1/ai/predictions/{id}/review`).
   - **Duplicate Detector**: Scores candidates across GPS distance, observation time delta, 64-bit dHash Hamming similarity, RGB histogram cosine similarity, and TF-IDF n-gram text similarity. Always returns ranked suggestions for human review — never auto-discards reports.
4. **Field Verification & Inspection Lifecycle (`/api/v1/incidents/{id}/verify`, `/api/v1/inspections`)**:
   - RBAC (`ADMIN` / `FIELD_WORKER`) transitions incidents (`VERIFIED`, `RESOLVED`, `STALE`, `REJECTED`), updates linked `RoadSegment.accessibility_status` (`OPEN`, `CAUTION`, `RESTRICTED`, `CLOSED`), attaches field evidence, and appends immutable `audit_logs` records.
5. **Explainable Risk, Exposure & Routing (`/api/v1/risk/*`, `/api/v1/geo/asset-exposures`, `/api/v1/routes/analyze`)**:
   - **Risk Engine**: Transparent rule-based scoring (`floodlens-rule-risk-v1.0`) across severity, freshness, road accessibility, nearby critical assets, rainfall (`UNKNOWN` until IMD feed connected), and elevation (`UNKNOWN` until DEM loaded). Segments with missing observations and `UNKNOWN` road status receive `priority_category="UNKNOWN"` and `risk_score=null` — **never** `SAFE`.
   - **Asset Exposure**: Uses NetworkX road-connectivity + Haversine distance to separate `PHYSICALLY_AFFECTED` (<60 m active incident), `ACCESS_AT_RISK` (connected 1-hop access road restricted/incident-affected), and `INSUFFICIENT_INFO`.
   - **Route Impact Analysis**: Builds a directed NetworkX graph over Wakad OSM segments, excludes confirmed `CLOSED` segments in `HAZARD_AWARE_PRIMARY`, penalizes `RESTRICTED`/`CAUTION`/reported hazards, and generates an `ALTERNATIVE_DETOUR` corridor with explicit safety warnings.

---

## 3. Production & Safety Guardrails

- **No Fabricated Civic Telemetry**: Unconnected external feeds (IMD rainfall, Bhuvan elevation, PCMC sub-ward polygons) explicitly render `DATA UNAVAILABLE` or `UNKNOWN`.
- **Clear Demo Separation**: Any simulated testing scenario is strictly opt-in (`scripts/seed_demo_scenario.py`) and flagged `is_demo=True` (`DEMO DATA` badges across API & UI).
- **Security**: Argon2id password hashing, JWT Bearer auth with role checks (`ADMIN`, `FIELD_WORKER`, `CITIZEN`), HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), EXIF privacy stripping, and zero secrets in `NEXT_PUBLIC_*` variables.
