"""Log ingestion and search endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.schemas import (
    LogEntryResponse,
    LogFilterParams,
    LogIngestRequest,
    LogIngestResponse,
)
from backend.app.services.log_service import LogService
from backend.ingestion.generator import generate_log_lines

router = APIRouter()


@router.post("/ingest", response_model=LogIngestResponse)
def ingest_logs(payload: LogIngestRequest, db: Session = Depends(get_db)) -> LogIngestResponse:
    """Ingest a batch of raw log lines."""
    service = LogService(db)
    return service.ingest_lines(payload.lines)


@router.post("/generate", response_model=LogIngestResponse)
def generate_and_ingest(
    count: int = Query(default=200, ge=10, le=5000),
    db: Session = Depends(get_db),
) -> LogIngestResponse:
    """Generate synthetic logs and ingest them."""
    lines = generate_log_lines(count=count)
    service = LogService(db)
    return service.ingest_lines(lines)


@router.get("", response_model=list[LogEntryResponse])
def list_logs(
    service: str | None = None,
    level: str | None = None,
    source_format: str | None = None,
    trace_id: str | None = None,
    search: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[LogEntryResponse]:
    """Search and filter ingested logs."""
    filters = LogFilterParams(
        service=service,
        level=level,
        source_format=source_format,
        trace_id=trace_id,
        search=search,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        offset=offset,
    )
    entries = LogService(db).list_logs(filters)
    return [LogEntryResponse.model_validate(entry) for entry in entries]
