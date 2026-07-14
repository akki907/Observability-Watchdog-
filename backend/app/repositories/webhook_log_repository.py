"""Webhook log repository."""

from sqlalchemy.orm import Session

from backend.app.models.models import WebhookLog


class WebhookLogRepository:
    """Data access for webhook delivery logs."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, webhook_log: WebhookLog) -> WebhookLog:
        """Persist a webhook log entry."""
        self._session.add(webhook_log)
        self._session.flush()
        return webhook_log
