"""Pydantic v2 request and response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LogIngestRequest(BaseModel):
    """Batch log ingestion payload."""

    lines: list[str] = Field(..., min_length=1, description="Raw log lines to ingest")


class LogIngestResponse(BaseModel):
    """Result of log ingestion."""

    ingested_count: int
    parsed_count: int
    failed_count: int
    anomalies_detected: int
    alerts_triggered: int


class LogEntryResponse(BaseModel):
    """Single log entry response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    level: str
    service: str
    message: str
    latency_ms: float | None
    status_code: int | None
    trace_id: str | None
    source_format: str
    raw_line: str
    ingested_at: datetime


class LogFilterParams(BaseModel):
    """Query filters for log search."""

    service: str | None = None
    level: str | None = None
    source_format: str | None = None
    trace_id: str | None = None
    search: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class AnomalyResponse(BaseModel):
    """Detected anomaly response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    detector_type: str
    metric_name: str
    value: float
    threshold: float
    z_score: float | None
    window_start: datetime
    window_end: datetime
    detected_at: datetime
    log_entry_ids: str


class AlertResponse(BaseModel):
    """Alert response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    anomaly_id: int
    severity: str
    message: str
    channel: str
    payload: str
    acknowledged: bool
    acknowledged_at: datetime | None
    created_at: datetime


class AlertAckResponse(BaseModel):
    """Alert acknowledgement response."""

    id: int
    acknowledged: bool
    acknowledged_at: datetime | None


class IncidentResponse(BaseModel):
    """Incident analysis response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    anomaly_id: int
    summary: str
    root_cause: str
    severity: str
    confidence: float
    recommendations: str
    analysis_source: str
    agent_trace: str
    created_at: datetime


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    log_count: int
    anomaly_count: int
    alert_count: int
    unacknowledged_alerts: int


class WebhookPayload(BaseModel):
    """Simulated webhook payload."""

    alert_id: int
    severity: str
    message: str
    anomaly_id: int
    detector_type: str
    metric_name: str
    value: float
    timestamp: datetime
