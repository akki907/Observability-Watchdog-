"""Simulated webhook client."""

import json
from datetime import datetime

import httpx
import structlog

from backend.app.config import get_settings
from backend.app.models.models import Alert, WebhookLog
from backend.app.repositories.webhook_log_repository import WebhookLogRepository
from backend.app.schemas.schemas import WebhookPayload

logger = structlog.get_logger(__name__)


class WebhookClient:
    """Send alert payloads to a mock webhook endpoint."""

    def __init__(self, repository: WebhookLogRepository, url: str | None = None) -> None:
        self._repository = repository
        self._url = url or get_settings().webhook_url

    def send(self, alert: Alert, anomaly_type: str, metric_name: str, value: float) -> WebhookLog:
        """POST alert payload to webhook and persist delivery log."""
        payload = WebhookPayload(
            alert_id=alert.id,
            severity=alert.severity,
            message=alert.message,
            anomaly_id=alert.anomaly_id,
            detector_type=anomaly_type,
            metric_name=metric_name,
            value=value,
            timestamp=datetime.utcnow(),
        )
        payload_json = payload.model_dump_json()

        try:
            response = httpx.post(
                self._url,
                content=payload_json,
                headers={"Content-Type": "application/json"},
                timeout=5.0,
            )
            status_code = response.status_code
        except httpx.HTTPError as exc:
            logger.warning("webhook_delivery_failed", error=str(exc))
            status_code = 503

        webhook_log = WebhookLog(
            alert_id=alert.id,
            url=self._url,
            payload=payload_json,
            response_status=status_code,
        )
        saved = self._repository.create(webhook_log)
        logger.info(
            "webhook_sent",
            alert_id=alert.id,
            url=self._url,
            status=status_code,
            payload=json.loads(payload_json),
        )
        return saved
