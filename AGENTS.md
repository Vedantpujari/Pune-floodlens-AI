# Pune FloodLens AI — Project Rules

## Architecture & Stack
- **Monorepo-style modular monolith** focused on Wakad, Pimpri-Chinchwad (PCMC), Maharashtra.
- **Frontend (`frontend/`):** Next.js 15, React 19, TypeScript, Tailwind CSS v4, React Leaflet, Recharts, Lucide Icons.
  - Entry & layout: `frontend/src/app/`
  - Feature panels/modals/maps: `frontend/src/components/`
  - API client & shared types: `frontend/src/lib/api.ts`, `frontend/src/types/floodlens.ts`
- **Backend (`backend/`):** Python, FastAPI, SQLAlchemy 2, Alembic (`0001`–`0005`), GeoAlchemy2, Shapely, Pydantic v2, Argon2id, PyJWT, NetworkX, ONNX Runtime.
  - Routes: `backend/app/api/v1/`
  - Business logic: `backend/app/services/`
  - Dev DB defaults to SQLite (`DATABASE_URL=sqlite:///./floodlens_dev.db`); Docker/prod uses PostGIS (`postgis/postgis:16-3.4`).

## Domain & Safety Guardrails
- **Honest data states:** Never display missing or stale observations/layers as `SAFE`. Keep `UNKNOWN` and `DATA UNAVAILABLE` explicit (e.g., IMD live rainfall, elevation/ward layers).
- **Demo data separation:** Keep seeded review entries clearly labeled `[DEMO DATA]`.
- **Privacy & disclaimers:** Preserve automatic EXIF/GPS stripping on uploaded photos (`report_media`) and do not remove PCMC/IMD safety disclaimers.
- **No auto-discarding reports:** Duplicate detection suggests matches for human review only.
- **Keep backend compatibility:** Any SQLAlchemy/Alembic model change must keep both SQLite local dev and PostgreSQL/PostGIS working.

## Verification Commands (Windows PowerShell)
- Backend tests (from `backend/`): `.\.venv\Scripts\python.exe -m pytest -v`
- Frontend typecheck (from `frontend/`): `npx tsc --noEmit`
- Frontend build (from `frontend/`): `npm run build`
