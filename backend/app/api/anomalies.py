"""Anomaly endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.schemas import AnomalyResponse
from backend.app.services.anomaly_service import AnomalyService

router = APIRouter()


@router.get("", response_model=list[AnomalyResponse])
def list_anomalies(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AnomalyResponse]:
    """List detected anomalies."""
    anomalies = AnomalyService(db).list_anomalies(limit=limit, offset=offset)
    return [AnomalyResponse.model_validate(item) for item in anomalies]
