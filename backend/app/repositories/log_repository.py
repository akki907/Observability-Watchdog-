"""Log entry repository."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.models import LogEntry
from backend.app.schemas.schemas import LogFilterParams


class LogRepository:
    """Data access for log entries."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, entry: LogEntry) -> LogEntry:
        """Persist a single log entry."""
        self._session.add(entry)
        self._session.flush()
        return entry

    def create_many(self, entries: list[LogEntry]) -> list[LogEntry]:
        """Persist multiple log entries."""
        self._session.add_all(entries)
        self._session.flush()
        return entries

    def get_by_id(self, entry_id: int) -> LogEntry | None:
        """Fetch log entry by ID."""
        return self._session.get(LogEntry, entry_id)

    def list_filtered(self, filters: LogFilterParams) -> list[LogEntry]:
        """Return log entries matching filters."""
        stmt = select(LogEntry).order_by(LogEntry.timestamp.desc())

        if filters.service:
            stmt = stmt.where(LogEntry.service == filters.service)
        if filters.level:
            stmt = stmt.where(LogEntry.level == filters.level)
        if filters.source_format:
            stmt = stmt.where(LogEntry.source_format == filters.source_format)
        if filters.trace_id:
            stmt = stmt.where(LogEntry.trace_id == filters.trace_id)
        if filters.search:
            stmt = stmt.where(LogEntry.message.contains(filters.search))
        if filters.start_time:
            stmt = stmt.where(LogEntry.timestamp >= filters.start_time)
        if filters.end_time:
            stmt = stmt.where(LogEntry.timestamp <= filters.end_time)

        stmt = stmt.offset(filters.offset).limit(filters.limit)
        return list(self._session.scalars(stmt).all())

    def count_all(self) -> int:
        """Return total log count."""
        return int(self._session.scalar(select(func.count()).select_from(LogEntry)) or 0)

    def list_in_window(
        self, window_start: datetime, window_end: datetime
    ) -> list[LogEntry]:
        """Return logs within a time window."""
        stmt = (
            select(LogEntry)
            .where(LogEntry.timestamp >= window_start)
            .where(LogEntry.timestamp <= window_end)
            .order_by(LogEntry.timestamp.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_recent(self, limit: int = 500) -> list[LogEntry]:
        """Return most recent log entries."""
        stmt = select(LogEntry).order_by(LogEntry.timestamp.desc()).limit(limit)
        return list(reversed(self._session.scalars(stmt).all()))
