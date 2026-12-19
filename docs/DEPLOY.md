# Free (\$0) Student Deployment Guide — Pune FloodLens AI

Deploy the full stack using free tiers with no paid hosting required:

| Layer | Service (Free Tier) | Folder |
| :--- | :--- | :--- |
| **Database (PostgreSQL + PostGIS)** | [Neon](https://neon.tech) Free Plan (0.5–1 GB, scale-to-zero, no card required) | — |
| **Backend API (FastAPI)** | [Render](https://render.com) Free Web Service | `backend/` |
| **Frontend (Next.js 15)** | [Vercel](https://vercel.com) Hobby Plan | `frontend/` |

> **Security Note:** Before deploying publicly, **do not** run `scripts/seed_dev_users.py` with default passwords. Create your own admin account or disable/rotate any seeded demo passwords, and set a strong random `JWT_SECRET_KEY`.

---

## 1. Push Project to GitHub

From the repository root:

```powershell
git init
git add .
git commit -m "Initial recruiter-ready release: Pune FloodLens AI"
git branch -M main
git remote add origin https://github.com/<your-username>/pune-floodlens-ai.git
git push -u origin main
```

---

## 2. Database — Neon Postgres (with PostGIS)

1. Create a free project on [Neon](https://neon.tech).
2. In the Neon SQL Editor, enable PostGIS:
   ```sql
   CREATE EXTENSION IF NOT EXISTS postgis;
   ```
3. Copy your pooled or direct Postgres connection string (`postgresql://...`) and change the scheme to `postgresql+psycopg://...` for SQLAlchemy 2 + psycopg3.

---

## 3. Backend — Render Free Web Service

1. Sign in to [Render](https://render.com) with GitHub → **New > Web Service**.
2. Select your `pune-floodlens-ai` repository.
3. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3 (or Docker using `backend/Dockerfile`)
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Add Environment Variables:
   - `APP_ENV` = `production`
   - `DATABASE_URL` = your Neon `postgresql+psycopg://...` URL
   - `JWT_SECRET_KEY` = strong random secret (32+ chars)
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app` (update after step 4)
5. Deploy and verify `https://<your-render-app>.onrender.com/api/v1/health` returns `200 OK`.

> **Tip:** Render Free Web Services sleep after inactivity, so the first request after idle takes ~30–60 seconds to wake up. Mention that cleanly in your GitHub README so recruiters know to wait a moment!

---

## 4. Frontend — Vercel Hobby Plan

1. Sign in to [Vercel](https://vercel.com) with GitHub → **Add New > Project**.
2. Import `pune-floodlens-ai`.
3. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Next.js
4. Add Environment Variables:
   - `NEXT_PUBLIC_API_BASE_URL` = `https://<your-render-app>.onrender.com/api/v1`
   - `NEXT_PUBLIC_DEFAULT_MAP_LAT` = `18.5987`
   - `NEXT_PUBLIC_DEFAULT_MAP_LNG` = `73.7604`
   - `NEXT_PUBLIC_DEFAULT_MAP_ZOOM` = `14`
5. Deploy, then copy your live `https://<your-vercel-app>.vercel.app` URL back into Render's `CORS_ORIGINS` environment variable and redeploy the backend.

---

## 5. Seed Initial Wakad OSM Roads & Assets

Run locally once pointing `DATABASE_URL` to your Neon connection string:

```powershell
Set-Location backend
$env:DATABASE_URL="postgresql+psycopg://<your-neon-url>"
.\.venv\Scripts\python.exe ..\scripts\import_osm_to_db.py
```

*(Optional for portfolio evaluation: run `..\scripts\seed_demo_scenario.py` to populate clearly-labeled `[DEMO DATA]` review incidents—remember to rotate dev passwords if you do.)*
