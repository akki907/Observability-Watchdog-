"""Log ingestion and query service."""

import json
from dataclasses import dataclass
from datetime import datetime

import structlog
from sqlalchemy.orm import Session

from backend.ai.analyzer import IncidentAnalyzer
from backend.alerts.engine import AlertEngine
from backend.app.models.models import Anomaly, LogEntry
from backend.app.repositories.alert_repository import AlertRepository
from backend.app.repositories.anomaly_repository import AnomalyRepository
from backend.app.repositories.incident_repository import IncidentRepository
from backend.app.repositories.log_repository import LogRepository
from backend.app.repositories.webhook_log_repository import WebhookLogRepository
from backend.app.schemas.schemas import LogFilterParams, LogIngestResponse
from backend.detectors.error_rate import ErrorRateDetector
from backend.detectors.latency import LatencyDetector
from backend.ingestion.parser import ParsedLogEntry, parse_log_line

logger = structlog.get_logger(__name__)


@dataclass
class IngestionPipelineResult:
    """Internal pipeline counters."""

    ingested_count: int
    parsed_count: int
    failed_count: int
    anomalies_detected: int
    alerts_triggered: int


class LogService:
    """Orchestrates log parsing, persistence, detection, and alerting."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._log_repository = LogRepository(session)
        self._anomaly_repository = AnomalyRepository(session)
        self._alert_repository = AlertRepository(session)
        self._incident_repository = IncidentRepository(session)
        self._webhook_log_repository = WebhookLogRepository(session)
        self._alert_engine = AlertEngine(self._alert_repository, self._webhook_log_repository)
        self._incident_analyzer = IncidentAnalyzer(session=session)
        self._detectors = [ErrorRateDetector(), LatencyDetector()]

    def ingest_lines(self, lines: list[str]) -> LogIngestResponse:
        """Parse, persist, detect anomalies, and trigger alerts."""
        parsed_entries: list[ParsedLogEntry] = []
        failed_count = 0

        for line in lines:
            parsed = parse_log_line(line)
            if parsed is None:
                failed_count += 1
                continue
            parsed_entries.append(parsed)

        orm_entries = [self._to_orm(entry) for entry in parsed_entries]
        if orm_entries:
            self._log_repository.create_many(orm_entries)

        pipeline = self._run_detection_pipeline(parsed_entries)
        self._session.commit()

        logger.info(
            "logs_ingested",
            ingested=len(lines),
            parsed=len(parsed_entries),
            failed=failed_count,
            anomalies=pipeline.anomalies_detected,
            alerts=pipeline.alerts_triggered,
        )

        return LogIngestResponse(
            ingested_count=len(lines),
            parsed_count=len(parsed_entries),
            failed_count=failed_count,
            anomalies_detected=pipeline.anomalies_detected,
            alerts_triggered=pipeline.alerts_triggered,
        )

    def list_logs(self, filters: LogFilterParams) -> list[LogEntry]:
        """Return filtered log entries."""
        return self._log_repository.list_filtered(filters)

    def get_recent_logs(self, limit: int = 500) -> list[LogEntry]:
        """Return recent logs for analytics."""
        return self._log_repository.list_recent(limit)

    def _run_detection_pipeline(self, entries: list[ParsedLogEntry]) -> IngestionPipelineResult:
        """Run detectors and alert engine on parsed entries."""
        anomalies_detected = 0
        alerts_triggered = 0

        if not entries:
            return IngestionPipelineResult(0, 0, 0, 0, 0)

        detection_results = []
        for detector in self._detectors:
            result = detector.detect(entries)
            if result is not None:
                detection_results.append(result)

        repeated_eval = self._alert_engine.evaluate_repeated_exceptions(entries)

        for result in detection_results:
            if not result.is_anomaly:
                continue

            anomaly = self._persist_anomaly(result)
            anomalies_detected += 1

            related_entries = [
                entries[index]
                for index in result.related_log_indices
                if 0 <= index < len(entries)
            ]
            analysis = self._incident_analyzer.analyze(anomaly, result, related_entries)
            incident = self._incident_analyzer.to_incident(anomaly, analysis)
            self._incident_repository.create(incident)

            evaluation = self._alert_engine.evaluate_detection(result)
            if evaluation.triggered:
                alert = self._alert_engine.create_alert(anomaly, evaluation, result)
                if analysis.analysis_source == "agent":
                    alert.message = f"Alert: {analysis.summary[:200]}"
                alerts_triggered += 1

        if repeated_eval.triggered:
            synthetic_result = detection_results[0] if detection_results else None
            if synthetic_result is not None:
                evaluation = repeated_eval
                anomaly = self._persist_anomaly(synthetic_result)
                anomalies_detected += 1
                self._alert_engine.create_alert(anomaly, evaluation, synthetic_result)
                alerts_triggered += 1

        return IngestionPipelineResult(
            ingested_count=len(entries),
            parsed_count=len(entries),
            failed_count=0,
            anomalies_detected=anomalies_detected,
            alerts_triggered=alerts_triggered,
        )

    def _persist_anomaly(self, result) -> Anomaly:
        """Save anomaly record from detection result."""
        anomaly = Anomaly(
            detector_type=result.detector_type,
            metric_name=result.metric_name,
            value=result.value,
            threshold=result.threshold,
            z_score=result.z_score,
            window_start=result.window_start,
            window_end=result.window_end,
            detected_at=datetime.utcnow(),
            log_entry_ids=json.dumps(result.related_log_indices),
        )
        return self._anomaly_repository.create(anomaly)

    @staticmethod
    def _to_orm(entry: ParsedLogEntry) -> LogEntry:
        """Map parsed entry to ORM model."""
        return LogEntry(
            timestamp=entry.timestamp,
            level=entry.level,
            service=entry.service,
            message=entry.message,
            latency_ms=entry.latency_ms,
            status_code=entry.status_code,
            trace_id=entry.trace_id,
            source_format=entry.source_format,
            raw_line=entry.raw_line,
            ingested_at=datetime.utcnow(),
        )
