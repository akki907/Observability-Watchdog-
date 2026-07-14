"""Tests for LangGraph incident agent and fallback behavior."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from backend.ai.agent.schemas import IncidentAnalysisOutput
from backend.ai.agent.tools import create_agent_tools
from backend.ai.analyzer import IncidentAnalyzer, RuleBasedAnalyzer
from backend.app.models.models import Anomaly, LogEntry
from backend.detectors.base import DetectionResult
from backend.ingestion.parser import ParsedLogEntry


def _detection() -> DetectionResult:
    """Build a sample detection result."""
    now = datetime.utcnow()
    return DetectionResult(
        detector_type="error_rate",
        metric_name="error_rate_pct",
        value=25.0,
        threshold=2.5,
        z_score=3.5,
        window_start=now,
        window_end=now,
        is_anomaly=True,
        related_log_indices=[0],
    )


def _anomaly() -> Anomaly:
    """Build a sample anomaly ORM object."""
    now = datetime.utcnow()
    return Anomaly(
        id=1,
        detector_type="error_rate",
        metric_name="error_rate_pct",
        value=25.0,
        threshold=2.5,
        z_score=3.5,
        window_start=now,
        window_end=now,
    )


def _related_entry() -> ParsedLogEntry:
    """Build a sample parsed log entry."""
    return ParsedLogEntry(
        timestamp=datetime.utcnow(),
        level="ERROR",
        service="payment-api",
        message="Connection timeout to downstream service",
        latency_ms=1500.0,
        status_code=503,
        trace_id="abc123",
        raw_line="raw",
    )


def test_rule_based_fallback_when_no_api_key(db_session: Session) -> None:
    """Analyzer falls back to rules when Gemini is not configured."""
    analyzer = IncidentAnalyzer(session=db_session)
    analysis = analyzer.analyze(_anomaly(), _detection(), [_related_entry()])

    assert analysis.analysis_source == "rule"
    assert analysis.summary
    assert len(analysis.recommendations) >= 2


def test_rule_based_analyzer_output_fields() -> None:
    """Rule-based analyzer returns expected severity and confidence."""
    analyzer = RuleBasedAnalyzer()
    analysis = analyzer.analyze(_anomaly(), _detection(), [_related_entry()])

    assert analysis.severity in {"high", "critical", "medium", "low"}
    assert 0.0 <= analysis.confidence <= 1.0


@patch("backend.ai.analyzer.IncidentAgentRunner")
def test_agent_path_when_available(
    mock_runner_cls: MagicMock,
    db_session: Session,
) -> None:
    """Analyzer uses LangGraph agent when runner succeeds."""
    mock_runner = MagicMock()
    mock_runner.is_available.return_value = True
    mock_runner.run.return_value = (
        IncidentAnalysisOutput(
            summary="Agent detected payment-api outage.",
            root_cause="Downstream dependency failure.",
            severity="high",
            confidence=0.88,
            recommendations=["Check payment-api pods.", "Review circuit breakers."],
        ),
        [{"type": "tool_call", "name": "summarize_errors", "args": {}}],
    )
    mock_runner_cls.return_value = mock_runner

    analyzer = IncidentAnalyzer(session=db_session)
    analysis = analyzer.analyze(_anomaly(), _detection(), [_related_entry()])

    assert analysis.analysis_source == "agent"
    assert analysis.agent_trace is not None
    assert len(analysis.agent_trace) == 1
    mock_runner.run.assert_called_once()


def test_to_incident_persists_agent_metadata(db_session: Session) -> None:
    """Incident ORM model stores analysis source and agent trace."""
    from backend.ai.analyzer import IncidentAnalysis

    analyzer = IncidentAnalyzer(session=db_session)
    analysis = IncidentAnalysis(
        summary="Test summary",
        root_cause="Test root cause",
        severity="high",
        confidence=0.9,
        recommendations=["Step 1", "Step 2"],
        analysis_source="agent",
        agent_trace=[{"type": "tool_call", "name": "search_logs"}],
    )
    incident = analyzer.to_incident(_anomaly(), analysis)

    assert incident.analysis_source == "agent"
    assert "search_logs" in incident.agent_trace


def test_summarize_errors_tool(db_session: Session) -> None:
    """summarize_errors tool aggregates ERROR logs from the database."""
    now = datetime.utcnow()
    db_session.add_all(
        [
            LogEntry(
                timestamp=now,
                level="ERROR",
                service="payment-api",
                message="Timeout",
                latency_ms=100.0,
                status_code=503,
                trace_id="t1",
                raw_line="raw1",
                ingested_at=now,
            ),
            LogEntry(
                timestamp=now,
                level="ERROR",
                service="payment-api",
                message="Timeout",
                latency_ms=120.0,
                status_code=503,
                trace_id="t2",
                raw_line="raw2",
                ingested_at=now,
            ),
        ]
    )
    db_session.flush()

    anomaly_context = {
        "window_end": now.isoformat(),
        "detector_type": "error_rate",
    }
    tools = create_agent_tools(db_session, anomaly_context)
    summarize_tool = next(tool for tool in tools if tool.name == "summarize_errors")
    result = summarize_tool.invoke({"minutes_back": 60})

    assert "Timeout" in result
    assert "payment-api" in result
