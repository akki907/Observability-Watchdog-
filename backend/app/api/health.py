"""Health endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.schemas import HealthResponse
from backend.app.services.health_service import HealthService

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)) -> HealthResponse:
    """Return aggregate health metrics."""
    return HealthService(db).get_health()
