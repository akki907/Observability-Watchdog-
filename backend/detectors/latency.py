"""EWMA-based latency spike detector."""

from datetime import datetime

from backend.app.config import get_settings
from backend.detectors.base import BaseDetector, DetectionResult
from backend.ingestion.parser import ParsedLogEntry


class LatencyDetector(BaseDetector):
    """Detect latency spikes using EWMA deviation."""

    def __init__(self, span: int | None = None, z_threshold: float | None = None) -> None:
        settings = get_settings()
        self._span = span or settings.ewma_span
        self._z_threshold = z_threshold or settings.anomaly_zscore_threshold
        self._alpha = 2.0 / (self._span + 1)

    def detect(self, entries: list[ParsedLogEntry]) -> DetectionResult | None:
        """Detect latency anomaly using EWMA."""
        latencies = [
            (index, entry.latency_ms)
            for index, entry in enumerate(entries)
            if entry.latency_ms is not None
        ]
        if len(latencies) < self._span:
            return None

        ewma = latencies[0][1]
        variance = 0.0
        deviations: list[float] = []

        for _, latency in latencies:
            deviation = latency - ewma
            ewma = self._alpha * latency + (1 - self._alpha) * ewma
            variance = self._alpha * (deviation**2) + (1 - self._alpha) * variance
            std_dev = variance**0.5 or 0.001
            deviations.append(abs(latency - ewma) / std_dev)

        latest_index, latest_latency = latencies[-1]
        latest_z = deviations[-1]
        window_start = entries[0].timestamp
        window_end = entries[-1].timestamp

        related_indices = [
            index
            for index, latency in latencies[-5:]
            if latency >= latest_latency * 0.9
        ]

        return DetectionResult(
            detector_type="latency",
            metric_name="latency_ms",
            value=latest_latency,
            threshold=self._z_threshold,
            z_score=latest_z,
            window_start=window_start,
            window_end=window_end,
            is_anomaly=latest_z >= self._z_threshold,
            related_log_indices=related_indices or [latest_index],
        )
