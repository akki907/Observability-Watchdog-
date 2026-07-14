"""Alert repository."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.models import Alert


class AlertRepository:
    """Data access for alerts."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, alert: Alert) -> Alert:
        """Persist an alert."""
        self._session.add(alert)
        self._session.flush()
        return alert

    def get_by_id(self, alert_id: int) -> Alert | None:
        """Fetch alert by ID."""
        return self._session.get(Alert, alert_id)

    def list_all(
        self, acknowledged: bool | None = None, limit: int = 100, offset: int = 0
    ) -> list[Alert]:
        """List alerts with optional acknowledgement filter."""
        stmt = select(Alert).order_by(Alert.created_at.desc())
        if acknowledged is not None:
            stmt = stmt.where(Alert.acknowledged == acknowledged)
        stmt = stmt.offset(offset).limit(limit)
        return list(self._session.scalars(stmt).all())

    def acknowledge(self, alert_id: int) -> Alert | None:
        """Mark alert as acknowledged."""
        alert = self.get_by_id(alert_id)
        if alert is None:
            return None
        alert.acknowledged = True
        alert.acknowledged_at = datetime.utcnow()
        self._session.flush()
        return alert

    def count_all(self) -> int:
        """Return total alert count."""
        return int(self._session.scalar(select(func.count()).select_from(Alert)) or 0)

    def count_unacknowledged(self) -> int:
        """Return unacknowledged alert count."""
        stmt = select(func.count()).select_from(Alert).where(Alert.acknowledged.is_(False))
        return int(self._session.scalar(stmt) or 0)
