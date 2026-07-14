"""Anomaly query service."""

from sqlalchemy.orm import Session

from backend.app.models.models import Anomaly
from backend.app.repositories.anomaly_repository import AnomalyRepository


class AnomalyService:
    """Business logic for anomaly queries."""

    def __init__(self, session: Session) -> None:
        self._repository = AnomalyRepository(session)

    def list_anomalies(self, limit: int = 100, offset: int = 0) -> list[Anomaly]:
        """Return paginated anomalies."""
        return self._repository.list_all(limit=limit, offset=offset)

    def count_anomalies(self) -> int:
        """Return total anomaly count."""
        return self._repository.count_all()
