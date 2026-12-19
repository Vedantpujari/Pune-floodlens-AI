# Pune FloodLens AI

**From Flood Intelligence to Faster Civic Action.**

[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-09090b)](https://pune-floodlens-ai.vercel.app)
[![API Docs](https://img.shields.io/badge/API_Docs-FastAPI_Swagger-2563eb)](https://pune-floodlens-api.vercel.app/docs)
[![CI — Backend & Frontend](https://img.shields.io/badge/CI-GitHub_Actions-2563eb)](#verification--tests)
[![Frontend](https://img.shields.io/badge/Frontend-Next.js_15_·_React_19_·_TypeScript-09090b)](#architecture--tech-stack)
[![Backend](https://img.shields.io/badge/Backend-FastAPI_·_SQLAlchemy_2_·_PostGIS-2563eb)](#architecture--tech-stack)
[![License: MIT](https://img.shields.io/badge/License-MIT-16a34a)](LICENSE)

> **Live Prototype:** [pune-floodlens-ai.vercel.app](https://pune-floodlens-ai.vercel.app) · **API Docs:** [pune-floodlens-api.vercel.app/docs](https://pune-floodlens-api.vercel.app/docs)  
> *(The public demo runs on free Vercel serverless hosting with auto-seeded OpenStreetMap Wakad data and labeled `[DEMO DATA]` records. It uses ephemeral SQLite on cold starts unless connected to PostgreSQL/PostGIS via `DATABASE_URL`.)*

An AI-assisted urban flood impact intelligence and civic-tech decision-support platform built for **Pimpri-Chinchwad Municipal Corporation (PCMC)**, focused on **Wakad, Pimpri-Chinchwad, Maharashtra, India**.

![Pune FloodLens AI Interactive Demo](docs/demo.gif)

> **Important Disclaimer:** Pune FloodLens AI complements existing municipal and meteorological workflows. It does **not** replace official PCMC emergency management systems or India Meteorological Department (IMD) forecasts and warnings. Missing or stale observations are explicitly surfaced as `UNKNOWN` / `DATA UNAVAILABLE`—never as `SAFE`.

---

## The Problem → How It Helps Government (PCMC)

| Urban Monsoon Challenge | How Pune FloodLens AI Solves It |
| :--- | :--- |
| Waterlogging reports arrive fragmented across phone calls and social media | Centralizes geo-tagged citizen reports snapped to **2,461 real Wakad OpenStreetMap road segments** |
| Duplicate reports overload inspectors during peak rainfall | Uses a **5-signal duplicate detector** (GPS distance, time delta, 64-bit dHash, RGB histogram, TF-IDF text) to suggest matches for human review—never auto-discarding |
| Emergency planners lack clarity on blocked hospital & school access | Combines rule-based risk scoring with **geospatial + road-network exposure** across **86 real Wakad civic facilities** |
| Standard GPS routes can send vehicles through closed/flooded streets | Computes **NetworkX hazard-aware detours** excluding confirmed `CLOSED` segments and comparing against shortest baseline paths |
| Citizen photos leak private location/device metadata | Automatically **strips EXIF/GPS metadata** on upload before storing sanitized media |
| Unverified rumors or missing feeds get mistaken for "safe" roads | Enforces explicit `VERIFIED` / `UNVERIFIED` / `STALE` / `DEMO DATA` badges and **immutable RBAC audit logs** |

---

## Key Engineering Highlights (For Reviewers & Interviewers)

- **Dual-Database Geospatial Architecture:** Runs **PostgreSQL + PostGIS** (`LINESTRING` / `POINT` SRID 4326 + GIST indexes) in Docker/production and falls back seamlessly to **SQLite** for instant local development—managed via **Alembic (`0001`–`0005`)**.
- **Security & Privacy by Design:** **Argon2id** password hashing, **JWT RBAC** (`ADMIN`, `FIELD_WORKER`, `CITIZEN`), strict server-side image validation (JPEG/PNG/WEBP, max 8 MB), automatic **EXIF/GPS stripping**, and append-only `audit_logs`.
- **Transparent, Honest AI & Risk Pipelines:** Visual waterlogging classifier (5 categories + usability gating + optional ONNX Runtime weights) paired with an explicit non-depth-measurement disclaimer; explainable rule-based risk engine (`UNKNOWN` ≠ `SAFE`).
- **First-Time Visitor Onboarding:** Built-in **Quick Guide** modal (module tour, Problem & Gov Impact summary, RBAC roles), one-click **Fill Sample** demo report button (`[DEMO DATA]` labeled), and clean **white + royal blue + black** civic UI.
- **Automated Verification & CI:** GitHub Actions workflow covering FastAPI integration/security tests (`pytest`) plus Next.js TypeScript & production build checks (`tsc --noEmit`, `next build`).

---

## System Architecture

```mermaid
flowchart LR
    Citizen["Citizen / Inspector / Admin"] --> Web["Next.js 15 + React 19 + Leaflet + Recharts"]
    Web -->|REST + JWT| API["FastAPI Modular Monolith"]
    API --> Auth["RBAC + Argon2id + Audit Logs"]
    API --> Geo["OSM Wakad Graph (NetworkX Routing)"]
    API --> AI["Visual Classifier + 5-Signal Duplicate Detector"]
    API --> Risk["Rule-Based Risk & Facility Exposure Engine"]
    API --> Media["EXIF/GPS Stripping Storage"]
    API --> DB[("PostGIS (Prod) / SQLite (Local Dev)")]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete system design, schema breakdown, and safety guardrails.

---

## Architecture & Tech Stack

- **Frontend (`frontend/`):** Next.js 15, React 19, TypeScript, Tailwind CSS v4, React Leaflet (Canvas-backed GeoJSON rendering for 2,400+ roads), Recharts, Lucide Icons.
- **Backend (`backend/`):** Python, FastAPI, SQLAlchemy 2, Alembic (`0001`–`0005`), GeoAlchemy2, Shapely, Pydantic v2, Argon2id (`argon2-cffi`), PyJWT.
- **AI / Geospatial:** Pillow, NumPy, SciPy, Scikit-learn (TF-IDF), ONNX Runtime, NetworkX.
- **Deployment:** Docker Compose (`postgis/postgis:16-3.4`, backend, frontend) or **\$0 free cloud deploy** via Neon + Render + Vercel (see [docs/DEPLOY.md](docs/DEPLOY.md)).

---

## Platform Modules

1. **Overview (Command Dashboard):** Live DB-backed KPIs, first-time visitor quick-start strip, explicit `DATA UNAVAILABLE` rainfall status, and OSM source attribution.
2. **Live Risk Map (Wakad GIS):** 2,461 real OSM road segments, 86 public assets, incident badges (`VERIFIED`, `UNVERIFIED`, `STALE`, `DEMO DATA`), search, filters, and click-to-report pin drop.
3. **Citizen Reporting & Privacy-Safe Media:** GPS or map pin input, one-click `[DEMO DATA]` sample fill, tracking code (`FL-WKD-...`), and EXIF-stripped photo upload.
4. **Incidents & Field Verification:** Nearest-road snapping, RBAC verification modal, and road accessibility state updates (`OPEN`, `CAUTION`, `RESTRICTED`, `CLOSED`, `UNKNOWN`).
5. **Critical Assets & Street Risk Engine:** Distinguishes `PHYSICALLY_AFFECTED`, `ACCESS_AT_RISK`, and `INSUFFICIENT_INFO`.
6. **Route Impact Analysis:** Compares `HAZARD_AWARE_PRIMARY`, `SHORTEST_BASELINE`, and `ALTERNATIVE_DETOUR` corridors over Wakad's directed road graph.
7. **Field Inspections & Analytics:** Inspector task dispatch/outcome tracking, Recharts weekly trends, hotspots, and verification turnaround stats.
8. **AI Intelligence:** Visual triage classifier + 5-signal duplicate report ranking for human review.
9. **Settings, RBAC & Audit Logs:** Role management, DB/dataset health, and immutable action log.

---

## Quick Start (Local Development)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
```
By default, `.env.example` uses SQLite (`DATABASE_URL=sqlite:///./floodlens_dev.db`) so it runs immediately without installing PostgreSQL locally.

### 2. Backend Setup (Port `8000`)
```powershell
Set-Location backend
python -m venv --system-site-packages .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply all Alembic migrations (0001 -> 0005)
alembic upgrade head

# Import real Wakad OpenStreetMap roads & public facilities
python ..\scripts\import_osm_to_db.py

# (Optional) Seed clearly-labeled [DEMO DATA] review scenario + local dev RBAC accounts
python ..\scripts\seed_demo_scenario.py
# To remove DEMO DATA later: python ..\scripts\seed_demo_scenario.py --reset

# Start FastAPI server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup (Port `3000`)
```powershell
Set-Location frontend
npm install
npm run dev
```

Open **`http://127.0.0.1:3000`** (API Swagger docs: `http://127.0.0.1:8000/docs`).

> **Note:** On `localhost` / `127.0.0.1`, the Sign In modal includes convenient role prefill buttons (`Citizen`, `Inspector`, `Admin`) for reviewing RBAC workflows after running `seed_demo_scenario.py`. These buttons stay hidden on non-local hosts.

### Docker Compose (PostgreSQL + PostGIS)
```powershell
docker compose up --build
```

### Free Cloud Deployment (\$0 Student Setup)
Follow [docs/DEPLOY.md](docs/DEPLOY.md) to deploy PostgreSQL + PostGIS (**Neon**), FastAPI (**Render**), and Next.js 15 (**Vercel**) completely free.

---

## Verification & Tests

```powershell
# Backend integration & security tests
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript & production build check
Set-Location frontend
npx tsc --noEmit
npm run build
```

---

## External Data Sources & Attribution

- **OpenStreetMap:** Wakad road network and civic facilities (`data/osm/wakad_roads.geojson`, `data/osm/wakad_assets.geojson`), licensed under **ODbL © OpenStreetMap contributors**.
- **India Meteorological Department (IMD):** Marked `DATA UNAVAILABLE` until an official open or authorized station feed is connected.
- **ISRO Bhuvan / PMC Open Data / PCMC:** Elevation, land-use, and official municipal ward polygon layers are marked `UNKNOWN` / `DATA UNAVAILABLE` until verified public layers are integrated.
