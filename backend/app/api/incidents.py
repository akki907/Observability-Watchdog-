"""Incident endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.schemas import IncidentResponse
from backend.app.services.incident_service import IncidentService

router = APIRouter()


@router.get("", response_model=list[IncidentResponse])
def list_incidents(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[IncidentResponse]:
    """List AI-generated incident reports."""
    incidents = IncidentService(db).list_incidents(limit=limit, offset=offset)
    return [IncidentResponse.model_validate(item) for item in incidents]
