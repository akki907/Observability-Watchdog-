"""Rolling-window error-rate z-score detector."""

import statistics
from collections import defaultdict
from datetime import datetime, timedelta

from backend.app.config import get_settings
from backend.detectors.base import BaseDetector, DetectionResult
from backend.ingestion.parser import ParsedLogEntry


class ErrorRateDetector(BaseDetector):
    """Detect error-rate spikes using z-score over rolling windows."""

    def __init__(self, window_seconds: int | None = None, z_threshold: float | None = None) -> None:
        settings = get_settings()
        self._window_seconds = window_seconds or settings.anomaly_window_seconds
        self._z_threshold = z_threshold or settings.anomaly_zscore_threshold

    def detect(self, entries: list[ParsedLogEntry]) -> DetectionResult | None:
        """Detect error-rate anomaly in the latest window."""
        if len(entries) < 10:
            return None

        window_end = max(entry.timestamp for entry in entries)
        window_start = window_end - timedelta(seconds=self._window_seconds)

        buckets: dict[datetime, list[ParsedLogEntry]] = defaultdict(list)
        for entry in entries:
            if entry.timestamp < window_start:
                continue
            bucket = entry.timestamp.replace(second=0, microsecond=0)
            buckets[bucket].append(entry)

        if len(buckets) < 3:
            return None

        error_rates: list[float] = []
        bucket_times: list[datetime] = []
        for bucket_time in sorted(buckets.keys()):
            bucket_entries = buckets[bucket_time]
            error_count = sum(1 for e in bucket_entries if e.level == "ERROR")
            rate = (error_count / len(bucket_entries)) * 100.0
            error_rates.append(rate)
            bucket_times.append(bucket_time)

        if len(error_rates) < 3:
            return None

        historical = error_rates[:-1]
        current = error_rates[-1]
        mean = statistics.mean(historical)
        stdev = statistics.pstdev(historical) or 0.001
        z_score = (current - mean) / stdev

        related_indices = [
            index
            for index, entry in enumerate(entries)
            if entry.timestamp >= bucket_times[-1] and entry.level == "ERROR"
        ]

        return DetectionResult(
            detector_type="error_rate",
            metric_name="error_rate_pct",
            value=current,
            threshold=self._z_threshold,
            z_score=z_score,
            window_start=window_start,
            window_end=window_end,
            is_anomaly=z_score >= self._z_threshold and current > 0,
            related_log_indices=related_indices,
        )
