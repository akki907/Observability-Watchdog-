"""Anomaly repository."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.models import Anomaly


class AnomalyRepository:
    """Data access for anomalies."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, anomaly: Anomaly) -> Anomaly:
        """Persist an anomaly."""
        self._session.add(anomaly)
        self._session.flush()
        return anomaly

    def get_by_id(self, anomaly_id: int) -> Anomaly | None:
        """Fetch anomaly by ID."""
        return self._session.get(Anomaly, anomaly_id)

    def list_all(self, limit: int = 100, offset: int = 0) -> list[Anomaly]:
        """List anomalies ordered by detection time."""
        stmt = (
            select(Anomaly)
            .order_by(Anomaly.detected_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def count_all(self) -> int:
        """Return total anomaly count."""
        return int(self._session.scalar(select(func.count()).select_from(Anomaly)) or 0)
