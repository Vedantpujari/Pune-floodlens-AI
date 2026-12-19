"""Pune FloodLens AI FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401
from app.models.report import Report
from app.models.road_segment import RoadSegment
from app.services.osm_importer import import_wakad_assets, import_wakad_roads
from sqlalchemy import func, select

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


import os


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Auto-seed real OpenStreetMap Wakad roads & assets on first startup if DB is empty."""
    if (
        settings.app_env.lower() == "production"
        and "dev-only-change-me" in settings.jwt_secret_key
    ):
        logger.warning(
            "SECURITY WARNING: Default JWT_SECRET_KEY is active in production mode. "
            "Set a strong random JWT_SECRET_KEY via environment variables."
        )
    try:
        # In serverless ephemeral SQLite mode (e.g. Vercel without Postgres), ensure schema exists.
        if os.environ.get("VERCEL") and not settings.is_postgres:
            Base.metadata.create_all(bind=engine)

        with SessionLocal() as db:
            road_count = db.scalar(select(func.count(RoadSegment.id))) or 0
            if road_count == 0:
                roads_file = settings.data_dir / "wakad_roads.geojson"
                assets_file = settings.data_dir / "wakad_assets.geojson"
                if roads_file.exists():
                    logger.info("Road table is empty; importing Wakad OSM roads from %s", roads_file)
                    import_wakad_roads(db, roads_file)
                if assets_file.exists():
                    logger.info("Importing Wakad OSM assets from %s", assets_file)
                    import_wakad_assets(db, assets_file)

            if settings.enable_demo_seed:
                demo_count = db.scalar(
                    select(func.count(Report.id)).where(Report.is_demo.is_(True))
                ) or 0
                if demo_count == 0:
                    from app.services.demo_seed import seed_lightweight_demo_records

                    logger.info("ENABLE_DEMO_SEED active; seeding labeled DEMO DATA records")
                    seed_lightweight_demo_records(db)
    except Exception as exc:
        logger.warning("Startup OSM auto-import skipped or failed: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Decision-support API for urban flood impact intelligence in Wakad, "
        "Pimpri-Chinchwad Municipal Corporation (PCMC). Complements official "
        "government systems; does not replace IMD or PCMC emergency services."
    ),
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach standard HTTP security headers to all API responses."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(api_router)


@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "tagline": "From Flood Intelligence to Faster Civic Action.",
        "docs_url": "/docs",
        "health_url": "/api/v1/health",
    }
