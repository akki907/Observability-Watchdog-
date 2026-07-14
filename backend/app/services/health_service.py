"""Health overview service."""

from sqlalchemy.orm import Session

from backend.app.repositories.alert_repository import AlertRepository
from backend.app.repositories.anomaly_repository import AnomalyRepository
from backend.app.repositories.log_repository import LogRepository
from backend.app.schemas.schemas import HealthResponse


class HealthService:
    """Aggregate health metrics."""

    def __init__(self, session: Session) -> None:
        self._log_repository = LogRepository(session)
        self._anomaly_repository = AnomalyRepository(session)
        self._alert_repository = AlertRepository(session)

    def get_health(self) -> HealthResponse:
        """Return system health summary."""
        return HealthResponse(
            status="ok",
            log_count=self._log_repository.count_all(),
            anomaly_count=self._anomaly_repository.count_all(),
            alert_count=self._alert_repository.count_all(),
            unacknowledged_alerts=self._alert_repository.count_unacknowledged(),
        )
