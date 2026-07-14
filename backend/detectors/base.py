"""Base anomaly detector interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from backend.ingestion.parser import ParsedLogEntry


@dataclass
class DetectionResult:
    """Result from an anomaly detector."""

    detector_type: str
    metric_name: str
    value: float
    threshold: float
    z_score: float | None
    window_start: datetime
    window_end: datetime
    is_anomaly: bool
    related_log_indices: list[int]


class BaseDetector(ABC):
    """Abstract base class for anomaly detectors."""

    @abstractmethod
    def detect(self, entries: list[ParsedLogEntry]) -> DetectionResult | None:
        """Run detection over parsed log entries."""
        raise NotImplementedError
