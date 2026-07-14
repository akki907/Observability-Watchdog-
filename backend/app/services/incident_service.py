"""Incident query service."""

from sqlalchemy.orm import Session

from backend.app.models.models import Incident
from backend.app.repositories.incident_repository import IncidentRepository


class IncidentService:
    """Business logic for incident queries."""

    def __init__(self, session: Session) -> None:
        self._repository = IncidentRepository(session)

    def list_incidents(self, limit: int = 100, offset: int = 0) -> list[Incident]:
        """Return paginated incidents."""
        return self._repository.list_all(limit=limit, offset=offset)

    def count_incidents(self) -> int:
        """Return total incident count."""
        return self._repository.count_all()
