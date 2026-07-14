"""Incident repository."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.models import Incident


class IncidentRepository:
    """Data access for incidents."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, incident: Incident) -> Incident:
        """Persist an incident."""
        self._session.add(incident)
        self._session.flush()
        return incident

    def get_by_id(self, incident_id: int) -> Incident | None:
        """Fetch incident by ID."""
        return self._session.get(Incident, incident_id)

    def list_all(self, limit: int = 100, offset: int = 0) -> list[Incident]:
        """List incidents ordered by creation time."""
        stmt = (
            select(Incident)
            .order_by(Incident.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def count_all(self) -> int:
        """Return total incident count."""
        return int(self._session.scalar(select(func.count()).select_from(Incident)) or 0)
