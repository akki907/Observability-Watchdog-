"""Incident analyzer facade with LangGraph agent and rule-based fallback."""

import json
from dataclasses import dataclass

import structlog
from sqlalchemy.orm import Session

from backend.ai.agent.runner import IncidentAgentRunner
from backend.app.models.models import Anomaly, Incident
from backend.detectors.base import DetectionResult
from backend.ingestion.parser import ParsedLogEntry

logger = structlog.get_logger(__name__)


@dataclass
class IncidentAnalysis:
    """Structured incident analysis output."""

    summary: str
    root_cause: str
    severity: str
    confidence: float
    recommendations: list[str]
    analysis_source: str = "rule"
    agent_trace: list[dict] | None = None


class RuleBasedAnalyzer:
    """Generate incident summaries using explainable rule-based templates."""

    def analyze(
        self,
        anomaly: Anomaly,
        result: DetectionResult,
        related_entries: list[ParsedLogEntry],
    ) -> IncidentAnalysis:
        """Produce incident analysis from anomaly context."""
        services = sorted({entry.service for entry in related_entries})
        service_label = ", ".join(services) if services else "unknown service"
        error_messages = [entry.message for entry in related_entries if entry.level == "ERROR"]

        if result.detector_type == "error_rate":
            summary = (
                f"Elevated error rate detected ({result.value:.1f}%) "
                f"across {service_label} during the observation window."
            )
            root_cause = (
                "Statistical spike in ERROR-level logs suggests downstream dependency "
                "failures or deployment regression."
            )
            recommendations = [
                "Inspect recent deployments for affected services.",
                "Check downstream dependency health and circuit breaker states.",
                "Review error log samples for common exception signatures.",
            ]
            severity = "critical" if result.value >= 20 else "high"
            confidence = min(0.95, 0.6 + (result.z_score or 0) * 0.05)

        elif result.detector_type == "latency":
            summary = (
                f"Latency spike detected ({result.value:.0f}ms) on {service_label} "
                f"exceeding EWMA baseline."
            )
            root_cause = (
                "Response time degradation likely caused by resource saturation, "
                "slow database queries, or network latency to dependencies."
            )
            recommendations = [
                "Profile slow endpoints and database query plans.",
                "Verify CPU/memory utilization on affected pods or hosts.",
                "Enable temporary request throttling if saturation persists.",
            ]
            severity = "critical" if result.value >= 4000 else "high"
            confidence = min(0.92, 0.55 + (result.z_score or 0) * 0.05)

        else:
            summary = f"Anomaly detected on metric {result.metric_name}."
            root_cause = "Unknown anomaly pattern; manual investigation required."
            recommendations = [
                "Collect additional logs around the anomaly window.",
                "Correlate with infrastructure metrics.",
            ]
            severity = "medium"
            confidence = 0.5

        if error_messages:
            top_error = max(set(error_messages), key=error_messages.count)
            root_cause = f"{root_cause} Most frequent error: '{top_error}'."

        return IncidentAnalysis(
            summary=summary,
            root_cause=root_cause,
            severity=severity,
            confidence=round(confidence, 2),
            recommendations=recommendations[:3],
            analysis_source="rule",
            agent_trace=None,
        )


class IncidentAnalyzer:
    """Facade: LangGraph agent primary, rule-based fallback."""

    def __init__(self, session: Session | None = None) -> None:
        self._session = session
        self._rule_analyzer = RuleBasedAnalyzer()
        self._agent_runner = IncidentAgentRunner(session) if session is not None else None

    def analyze(
        self,
        anomaly: Anomaly,
        result: DetectionResult,
        related_entries: list[ParsedLogEntry],
    ) -> IncidentAnalysis:
        """Produce incident analysis via agent or rule-based fallback."""
        if self._agent_runner is not None and self._agent_runner.is_available():
            try:
                output, trace = self._agent_runner.run(anomaly, result, related_entries)
                return IncidentAnalysis(
                    summary=output.summary,
                    root_cause=output.root_cause,
                    severity=output.severity,
                    confidence=output.confidence,
                    recommendations=output.recommendations,
                    analysis_source="agent",
                    agent_trace=trace,
                )
            except Exception as exc:
                logger.warning("incident_agent_failed", error=str(exc), anomaly_id=anomaly.id)

        return self._rule_analyzer.analyze(anomaly, result, related_entries)

    def to_incident(self, anomaly: Anomaly, analysis: IncidentAnalysis) -> Incident:
        """Convert analysis to ORM incident model."""
        return Incident(
            anomaly_id=anomaly.id,
            summary=analysis.summary,
            root_cause=analysis.root_cause,
            severity=analysis.severity,
            confidence=analysis.confidence,
            recommendations=json.dumps(analysis.recommendations),
            analysis_source=analysis.analysis_source,
            agent_trace=json.dumps(analysis.agent_trace or []),
        )
