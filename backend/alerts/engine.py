"""Alert rule evaluation engine."""

import json
from dataclasses import dataclass

from backend.app.config import get_settings
from backend.app.models.models import Alert, Anomaly
from backend.app.repositories.alert_repository import AlertRepository
from backend.app.repositories.webhook_log_repository import WebhookLogRepository
from backend.alerts.webhook import WebhookClient
from backend.detectors.base import DetectionResult
from backend.ingestion.parser import ParsedLogEntry


@dataclass
class AlertEvaluation:
    """Outcome of alert evaluation."""

    triggered: bool
    reason: str
    severity: str


class AlertEngine:
    """Evaluate detection results and trigger alerts."""

    def __init__(
        self,
        alert_repository: AlertRepository,
        webhook_log_repository: WebhookLogRepository,
    ) -> None:
        self._alert_repository = alert_repository
        self._webhook_client = WebhookClient(webhook_log_repository)
        self._settings = get_settings()

    def evaluate_detection(self, result: DetectionResult) -> AlertEvaluation:
        """Determine if a detection should trigger an alert."""
        if not result.is_anomaly:
            return AlertEvaluation(triggered=False, reason="no_anomaly", severity="info")

        if result.detector_type == "error_rate":
            if result.value >= self._settings.alert_error_rate_pct:
                severity = "critical" if result.value >= self._settings.alert_error_rate_pct * 2 else "high"
                return AlertEvaluation(
                    triggered=True,
                    reason="high_error_rate",
                    severity=severity,
                )
            return AlertEvaluation(triggered=False, reason="below_error_rate_threshold", severity="info")

        if result.detector_type == "latency":
            if result.value >= self._settings.alert_latency_ms:
                severity = "critical" if result.value >= self._settings.alert_latency_ms * 2 else "high"
                return AlertEvaluation(
                    triggered=True,
                    reason="latency_spike",
                    severity=severity,
                )
            return AlertEvaluation(triggered=False, reason="below_latency_threshold", severity="info")

        return AlertEvaluation(triggered=False, reason="unknown_detector", severity="info")

    def evaluate_repeated_exceptions(self, entries: list[ParsedLogEntry]) -> AlertEvaluation:
        """Trigger alert when repeated exceptions appear in recent logs."""
        error_messages = [entry.message for entry in entries if entry.level == "ERROR"]
        if not error_messages:
            return AlertEvaluation(triggered=False, reason="no_errors", severity="info")

        unique_errors = set(error_messages)
        repeated = len(error_messages) >= 5 and len(unique_errors) <= 2
        if repeated:
            return AlertEvaluation(
                triggered=True,
                reason="repeated_exceptions",
                severity="high",
            )
        return AlertEvaluation(triggered=False, reason="no_repeated_exceptions", severity="info")

    def create_alert(
        self,
        anomaly: Anomaly,
        evaluation: AlertEvaluation,
        result: DetectionResult,
    ) -> Alert:
        """Create alert record and dispatch simulated webhook."""
        payload = {
            "anomaly_id": anomaly.id,
            "detector_type": result.detector_type,
            "metric_name": result.metric_name,
            "value": result.value,
            "z_score": result.z_score,
            "reason": evaluation.reason,
        }
        alert = Alert(
            anomaly_id=anomaly.id,
            severity=evaluation.severity,
            message=f"Alert: {evaluation.reason} on {result.metric_name}={result.value:.2f}",
            channel="webhook",
            payload=json.dumps(payload),
        )
        saved = self._alert_repository.create(alert)
        self._webhook_client.send(
            saved,
            anomaly_type=result.detector_type,
            metric_name=result.metric_name,
            value=result.value,
        )
        return saved
