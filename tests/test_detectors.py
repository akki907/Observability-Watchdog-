"""Unit tests for anomaly detectors."""

from datetime import datetime, timedelta

from backend.detectors.error_rate import ErrorRateDetector
from backend.detectors.latency import LatencyDetector
from backend.ingestion.parser import ParsedLogEntry


def _entry(
    index: int,
    *,
    level: str = "INFO",
    latency_ms: float = 100.0,
) -> ParsedLogEntry:
    """Build a parsed log entry for tests."""
    timestamp = datetime(2026, 7, 14, 10, 0, 0) + timedelta(seconds=index)
    return ParsedLogEntry(
        timestamp=timestamp,
        level=level,
        service="payment-api",
        message="test message",
        latency_ms=latency_ms,
        status_code=500 if level == "ERROR" else 200,
        trace_id=f"trace-{index}",
        raw_line="raw",
    )


def test_error_rate_detector_flags_spike() -> None:
    """Error rate detector identifies elevated error windows."""
    entries = [_entry(i, level="INFO") for i in range(120)]
    for i in range(120, 180):
        entries.append(_entry(i, level="ERROR"))

    detector = ErrorRateDetector(window_seconds=3600, z_threshold=1.5)
    result = detector.detect(entries)

    assert result is not None
    assert result.is_anomaly is True
    assert result.detector_type == "error_rate"


def test_latency_detector_flags_spike() -> None:
    """Latency detector identifies EWMA spike."""
    entries = [_entry(i, latency_ms=100.0 + i) for i in range(15)]
    entries.append(_entry(15, latency_ms=5000.0))

    detector = LatencyDetector(span=5, z_threshold=1.0)
    result = detector.detect(entries)

    assert result is not None
    assert result.is_anomaly is True
    assert result.detector_type == "latency"
