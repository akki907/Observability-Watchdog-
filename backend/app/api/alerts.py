"""Alert endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.schemas import AlertAckResponse, AlertResponse
from backend.app.services.alert_service import AlertService

router = APIRouter()


@router.get("", response_model=list[AlertResponse])
def list_alerts(
    acknowledged: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AlertResponse]:
    """List alerts with optional acknowledgement filter."""
    alerts = AlertService(db).list_alerts(
        acknowledged=acknowledged, limit=limit, offset=offset
    )
    return [AlertResponse.model_validate(item) for item in alerts]


@router.patch("/{alert_id}/ack", response_model=AlertAckResponse)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)) -> AlertAckResponse:
    """Acknowledge an alert."""
    alert = AlertService(db).acknowledge_alert(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return AlertAckResponse(
        id=alert.id,
        acknowledged=alert.acknowledged,
        acknowledged_at=alert.acknowledged_at,
    )
