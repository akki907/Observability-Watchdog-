"""Top-level API router."""

from fastapi import APIRouter

from backend.app.api import alerts, anomalies, health, incidents, logs, webhook

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router, tags=["health"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(anomalies.router, prefix="/anomalies", tags=["anomalies"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["incidents"])
api_router.include_router(webhook.router, prefix="/webhook", tags=["webhook"])
