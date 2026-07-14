"""Incident agent runner with availability checks."""

import structlog
from sqlalchemy.orm import Session

from backend.ai.agent.graph import run_incident_graph
from backend.ai.agent.schemas import IncidentAnalysisOutput
from backend.app.config import Settings, get_settings
from backend.app.models.models import Anomaly
from backend.detectors.base import DetectionResult
from backend.ingestion.parser import ParsedLogEntry

logger = structlog.get_logger(__name__)


class IncidentAgentRunner:
    """Run LangGraph + Gemini incident investigation."""

    def __init__(self, session: Session, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()

    def is_available(self) -> bool:
        """Return True when agent can run with configured Gemini credentials."""
        return bool(
            self._settings.agent_enabled and self._settings.resolved_gemini_api_key
        )

    def run(
        self,
        anomaly: Anomaly,
        result: DetectionResult,
        related_entries: list[ParsedLogEntry],
    ) -> tuple[IncidentAnalysisOutput, list[dict]]:
        """Execute the LangGraph agent and return structured output plus trace."""
        if not self.is_available():
            raise RuntimeError("Incident agent is not configured")

        return run_incident_graph(
            session=self._session,
            anomaly=anomaly,
            result=result,
            related_entries=related_entries,
            settings=self._settings,
        )
