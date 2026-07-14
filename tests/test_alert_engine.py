"""Unit tests for alert engine."""

from datetime import datetime

import pytest
from sqlalchemy.orm import Session

from backend.alerts.engine import AlertEngine
from backend.app.models.models import Anomaly
from backend.app.repositories.alert_repository import AlertRepository
from backend.app.repositories.webhook_log_repository import WebhookLogRepository
from backend.detectors.base import DetectionResult
from backend.ingestion.parser import ParsedLogEntry


def _detection(
    detector_type: str,
    value: float,
    *,
    is_anomaly: bool = True,
) -> DetectionResult:
    """Build a detection result for tests."""
    now = datetime.utcnow()
    return DetectionResult(
        detector_type=detector_type,
        metric_name="test_metric",
        value=value,
        threshold=2.5,
        z_score=3.0,
        window_start=now,
        window_end=now,
        is_anomaly=is_anomaly,
        related_log_indices=[0],
    )


def test_alert_engine_triggers_on_high_error_rate(db_session: Session) -> None:
    """Alert engine triggers when error rate exceeds threshold."""
    engine = AlertEngine(AlertRepository(db_session), WebhookLogRepository(db_session))
    result = _detection("error_rate", value=25.0)
    evaluation = engine.evaluate_detection(result)

    assert evaluation.triggered is True
    assert evaluation.reason == "high_error_rate"


def test_alert_engine_triggers_on_latency_spike(db_session: Session) -> None:
    """Alert engine triggers when latency exceeds threshold."""
    engine = AlertEngine(AlertRepository(db_session), WebhookLogRepository(db_session))
    result = _detection("latency", value=3000.0)
    evaluation = engine.evaluate_detection(result)

    assert evaluation.triggered is True
    assert evaluation.reason == "latency_spike"


def test_alert_engine_detects_repeated_exceptions(db_session: Session) -> None:
    """Repeated exceptions trigger alert evaluation."""
    engine = AlertEngine(AlertRepository(db_session), WebhookLogRepository(db_session))
    now = datetime.utcnow()
    entries = [
        ParsedLogEntry(
            timestamp=now,
            level="ERROR",
            service="payment-api",
            message="Database query failed",
            latency_ms=100.0,
            status_code=500,
            trace_id="t1",
            raw_line="raw",
        )
        for _ in range(6)
    ]

    evaluation = engine.evaluate_repeated_exceptions(entries)
    assert evaluation.triggered is True
    assert evaluation.reason == "repeated_exceptions"


def test_create_alert_persists_record(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Creating an alert persists to database."""
    engine = AlertEngine(AlertRepository(db_session), WebhookLogRepository(db_session))
    anomaly = Anomaly(
        detector_type="error_rate",
        metric_name="error_rate_pct",
        value=20.0,
        threshold=2.5,
        z_score=3.0,
        window_start=datetime.utcnow(),
        window_end=datetime.utcnow(),
    )
    db_session.add(anomaly)
    db_session.flush()

    monkeypatch.setattr(
        engine._webhook_client,
        "send",
        lambda alert, anomaly_type, metric_name, value: None,
    )

    result = _detection("error_rate", value=20.0)
    evaluation = engine.evaluate_detection(result)
    alert = engine.create_alert(anomaly, evaluation, result)

    assert alert.id is not None
    assert alert.severity in {"high", "critical"}
