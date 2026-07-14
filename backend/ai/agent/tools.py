"""LangChain tools for incident investigation."""

import json
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from langchain_core.tools import StructuredTool
from sqlalchemy.orm import Session

from backend.app.repositories.log_repository import LogRepository
from backend.app.schemas.schemas import LogFilterParams


def create_agent_tools(
    session: Session,
    anomaly_context: dict[str, Any],
) -> list[StructuredTool]:
    """Build DB-backed tools bound to the current session and anomaly."""

    log_repository = LogRepository(session)

    def search_logs(
        service: str | None = None,
        level: str | None = None,
        search: str | None = None,
        minutes_back: int = 60,
        limit: int = 20,
    ) -> str:
        """Search ingested logs by service, level, message keyword, and time window."""
        window_end = anomaly_context.get("window_end")
        if isinstance(window_end, str):
            window_end = datetime.fromisoformat(window_end)
        end_time = window_end or datetime.utcnow()
        start_time = end_time - timedelta(minutes=minutes_back)

        filters = LogFilterParams(
            service=service,
            level=level,
            search=search,
            start_time=start_time,
            end_time=end_time,
            limit=min(limit, 50),
            offset=0,
        )
        entries = log_repository.list_filtered(filters)
        payload = [
            {
                "timestamp": entry.timestamp.isoformat(),
                "level": entry.level,
                "service": entry.service,
                "message": entry.message,
                "latency_ms": entry.latency_ms,
                "status_code": entry.status_code,
                "trace_id": entry.trace_id,
            }
            for entry in entries
        ]
        return json.dumps({"count": len(payload), "logs": payload}, default=str)

    def summarize_errors(minutes_back: int = 60) -> str:
        """Summarize top error messages and affected services in a time window."""
        window_end = anomaly_context.get("window_end")
        if isinstance(window_end, str):
            window_end = datetime.fromisoformat(window_end)
        end_time = window_end or datetime.utcnow()
        start_time = end_time - timedelta(minutes=minutes_back)

        filters = LogFilterParams(
            level="ERROR",
            start_time=start_time,
            end_time=end_time,
            limit=200,
            offset=0,
        )
        entries = log_repository.list_filtered(filters)
        if not entries:
            return json.dumps({"error_count": 0, "top_errors": [], "services": []})

        message_counts = Counter(entry.message for entry in entries)
        service_counts = Counter(entry.service for entry in entries)
        return json.dumps(
            {
                "error_count": len(entries),
                "top_errors": [
                    {"message": message, "count": count}
                    for message, count in message_counts.most_common(5)
                ],
                "services": [
                    {"service": service, "count": count}
                    for service, count in service_counts.most_common(5)
                ],
            }
        )

    def get_anomaly_context() -> str:
        """Return detector metrics and window bounds for the current anomaly."""
        return json.dumps(anomaly_context, default=str)

    return [
        StructuredTool.from_function(
            func=search_logs,
            name="search_logs",
            description="Search ingested logs filtered by service, level, keyword, and time window.",
        ),
        StructuredTool.from_function(
            func=summarize_errors,
            name="summarize_errors",
            description="Aggregate top ERROR messages and affected services in a time window.",
        ),
        StructuredTool.from_function(
            func=get_anomaly_context,
            name="get_anomaly_context",
            description="Return anomaly detector metrics and observation window.",
        ),
    ]
