"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1 import ai, analytics, auth, geo, health, incidents, inspections, reports, risk, routes

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(geo.router)
api_router.include_router(reports.router)
api_router.include_router(incidents.router)
api_router.include_router(inspections.router)
api_router.include_router(ai.router)
api_router.include_router(risk.router)
api_router.include_router(routes.router)
api_router.include_router(analytics.router)
