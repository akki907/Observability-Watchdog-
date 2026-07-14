"""Alert management service."""

from sqlalchemy.orm import Session

from backend.app.models.models import Alert
from backend.app.repositories.alert_repository import AlertRepository


class AlertService:
    """Business logic for alert operations."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repository = AlertRepository(session)

    def list_alerts(
        self, acknowledged: bool | None = None, limit: int = 100, offset: int = 0
    ) -> list[Alert]:
        """Return paginated alerts."""
        return self._repository.list_all(
            acknowledged=acknowledged, limit=limit, offset=offset
        )

    def acknowledge_alert(self, alert_id: int) -> Alert | None:
        """Acknowledge an alert."""
        alert = self._repository.acknowledge(alert_id)
        if alert is not None:
            self._session.commit()
        return alert

    def count_alerts(self) -> int:
        """Return total alert count."""
        return self._repository.count_all()

    def count_unacknowledged(self) -> int:
        """Return unacknowledged alert count."""
        return self._repository.count_unacknowledged()
