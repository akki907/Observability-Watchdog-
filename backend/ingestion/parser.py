"""Log line parser for structured, JSON, and platform-native log formats."""

import json
import re
from dataclasses import dataclass
from datetime import datetime

TIMESTAMP_FORMATS = (
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
)

STRUCTURED_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+\[(?P<level>\w+)\]\s+"
    r"(?P<service>\S+)\s+-\s+(?P<message>.+?)"
    r"(?:\s+latency=(?P<latency>\d+(?:\.\d+)?)ms)?"
    r"(?:\s+status=(?P<status>\d+))?"
    r"(?:\s+trace_id=(?P<trace_id>\S+))?$"
)

K8S_CRI_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+(?P<stream>stdout|stderr)\s+(?P<flag>[FP])\s+(?P<message>.+)$"
)

CLOUDWATCH_TAB_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\t(?P<request_id>[^\t]+)\t(?P<level>\w+)\t(?P<message>.+)$"
)


@dataclass
class ParsedLogEntry:
    """Parsed log fields extracted from a raw line."""

    timestamp: datetime
    level: str
    service: str
    message: str
    latency_ms: float | None
    status_code: int | None
    trace_id: str | None
    raw_line: str
    source_format: str = "generic"


def _parse_timestamp(value: str) -> datetime | None:
    """Try multiple timestamp formats."""
    normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
    try:
        return datetime.fromisoformat(normalized.replace("Z", ""))
    except ValueError:
        pass

    for fmt in TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _normalize_level(value: str | None, default: str = "INFO") -> str:
    """Normalize log level strings."""
    if not value:
        return default
    level = str(value).upper()
    if level in {"WARNING", "WARN"}:
        return "WARN"
    if level in {"ERR", "ERROR", "FATAL", "CRITICAL"}:
        return "ERROR"
    if level in {"DBG", "DEBUG"}:
        return "DEBUG"
    return level


def _parse_nested_message(message: str) -> tuple[str, str, float | None, int | None, str | None]:
    """Extract level/service/latency/status/trace from nested JSON in message."""
    stripped = message.strip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            return message, "unknown", None, None, None

        level = _normalize_level(data.get("level"))
        service = str(data.get("service", data.get("logger", "unknown")))
        latency = data.get("latency_ms", data.get("latency", data.get("duration_ms")))
        status = data.get("status_code", data.get("status", data.get("httpStatus")))
        trace_id = data.get("trace_id", data.get("traceId", data.get("requestId")))
        msg = str(data.get("message", data.get("msg", message)))
        return (
            msg,
            service,
            float(latency) if latency is not None else None,
            int(status) if status is not None else None,
            str(trace_id) if trace_id else None,
        )
    return message, "unknown", None, None, None


def _parse_azure_line(line: str) -> ParsedLogEntry | None:
    """Parse Azure Monitor / App Service diagnostic JSON log line."""
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None

    if not isinstance(data, dict):
        return None

    has_azure_shape = any(
        key in data for key in ("resourceId", "operationName", "category", "properties")
    )
    if not has_azure_shape:
        return None

    timestamp_raw = data.get("time") or data.get("timestamp")
    if not timestamp_raw:
        return None

    timestamp = _parse_timestamp(str(timestamp_raw))
    if timestamp is None:
        return None

    properties = data.get("properties") or {}
    if not isinstance(properties, dict):
        properties = {}

    level = _normalize_level(
        data.get("level") or properties.get("level") or properties.get("Level")
    )
    message = str(
        data.get("message")
        or properties.get("message")
        or properties.get("CsUriStem")
        or data.get("operationName")
        or "Azure diagnostic event"
    )
    service = str(
        data.get("resourceId")
        or data.get("appName")
        or properties.get("RoleInstance")
        or "azure-service"
    )
    if "/" in service:
        service = service.rsplit("/", 1)[-1]

    latency_raw = properties.get("TimeTaken") or properties.get("durationMs")
    status_raw = properties.get("ScStatus") or properties.get("statusCode")
    trace_id = properties.get("RequestId") or data.get("correlationId")

    return ParsedLogEntry(
        timestamp=timestamp,
        level=level,
        service=service,
        message=message,
        latency_ms=float(latency_raw) if latency_raw is not None else None,
        status_code=int(status_raw) if status_raw is not None else None,
        trace_id=str(trace_id) if trace_id else None,
        raw_line=line,
        source_format="azure",
    )


def _parse_cloudwatch_line(line: str) -> ParsedLogEntry | None:
    """Parse AWS CloudWatch tab-delimited or JSON export log line."""
    tab_match = CLOUDWATCH_TAB_PATTERN.match(line)
    if tab_match:
        groups = tab_match.groupdict()
        timestamp = _parse_timestamp(groups["timestamp"])
        if timestamp is None:
            return None

        return ParsedLogEntry(
            timestamp=timestamp,
            level=_normalize_level(groups["level"]),
            service="aws-lambda",
            message=groups["message"],
            latency_ms=None,
            status_code=None,
            trace_id=groups["request_id"],
            raw_line=line,
            source_format="cloudwatch",
        )

    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None

    if not isinstance(data, dict):
        return None

    if "@timestamp" not in data and "@message" not in data:
        return None

    timestamp_raw = data.get("@timestamp") or data.get("timestamp")
    if not timestamp_raw:
        return None

    timestamp = _parse_timestamp(str(timestamp_raw))
    if timestamp is None:
        return None

    message = str(data.get("@message") or data.get("message") or "")
    log_stream = str(data.get("@logStream") or data.get("logStream") or "cloudwatch")
    service = log_stream.split("/")[0] if "/" in log_stream else log_stream

    level = "INFO"
    status_code = None
    latency_ms = None
    trace_id = data.get("requestId")

    if message.startswith("{"):
        try:
            inner = json.loads(message)
            level = _normalize_level(inner.get("level", level))
            service = str(inner.get("service", service))
            latency_ms = inner.get("latency_ms", inner.get("duration_ms"))
            status_code = inner.get("status_code", inner.get("status"))
            trace_id = inner.get("trace_id", trace_id)
            message = str(inner.get("message", message))
        except json.JSONDecodeError:
            pass

    return ParsedLogEntry(
        timestamp=timestamp,
        level=level,
        service=service,
        message=message,
        latency_ms=float(latency_ms) if latency_ms is not None else None,
        status_code=int(status_code) if status_code is not None else None,
        trace_id=str(trace_id) if trace_id else None,
        raw_line=line,
        source_format="cloudwatch",
    )


def _parse_k8s_line(line: str) -> ParsedLogEntry | None:
    """Parse Kubernetes CRI/containerd or Docker JSON log driver line."""
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        data = None

    if isinstance(data, dict) and "log" in data and "stream" in data:
        timestamp_raw = data.get("time") or data.get("timestamp")
        if not timestamp_raw:
            return None
        timestamp = _parse_timestamp(str(timestamp_raw))
        if timestamp is None:
            return None

        message = str(data.get("log", "")).strip()
        stream = str(data.get("stream", "stdout"))
        default_level = "ERROR" if stream == "stderr" else "INFO"
        msg, service, latency_ms, status_code, trace_id = _parse_nested_message(message)
        if service == "unknown":
            service = "k8s-container"

        nested_level = None
        if message.startswith("{"):
            try:
                nested = json.loads(message)
                nested_level = _normalize_level(nested.get("level"))
            except json.JSONDecodeError:
                nested_level = None

        return ParsedLogEntry(
            timestamp=timestamp,
            level=nested_level or default_level,
            service=service,
            message=msg,
            latency_ms=latency_ms,
            status_code=status_code,
            trace_id=trace_id,
            raw_line=line,
            source_format="k8s",
        )

    cri_match = K8S_CRI_PATTERN.match(line)
    if cri_match:
        groups = cri_match.groupdict()
        timestamp = _parse_timestamp(groups["timestamp"])
        if timestamp is None:
            return None

        message = groups["message"]
        stream = groups["stream"]
        default_level = "ERROR" if stream == "stderr" else "INFO"
        msg, service, latency_ms, status_code, trace_id = _parse_nested_message(message)
        if service == "unknown":
            service = "k8s-pod"

        nested_level = None
        if message.strip().startswith("{"):
            try:
                nested = json.loads(message.strip())
                nested_level = _normalize_level(nested.get("level"))
            except json.JSONDecodeError:
                nested_level = None

        return ParsedLogEntry(
            timestamp=timestamp,
            level=nested_level or default_level,
            service=service,
            message=msg,
            latency_ms=latency_ms,
            status_code=status_code,
            trace_id=trace_id,
            raw_line=line,
            source_format="k8s",
        )

    return None


def _parse_json_line(line: str) -> ParsedLogEntry | None:
    """Parse generic JSON-formatted log line."""
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None

    if not isinstance(data, dict):
        return None

    if any(key in data for key in ("resourceId", "operationName", "@timestamp", "@message", "log")):
        return None

    timestamp_raw = data.get("timestamp") or data.get("time")
    if not timestamp_raw:
        return None

    if isinstance(timestamp_raw, (int, float)):
        timestamp = datetime.utcfromtimestamp(timestamp_raw)
    else:
        timestamp = _parse_timestamp(str(timestamp_raw))
        if timestamp is None:
            return None

    level = _normalize_level(str(data.get("level", "INFO")))
    service = str(data.get("service", "unknown"))
    message = str(data.get("message", ""))
    latency = data.get("latency_ms", data.get("latency"))
    status = data.get("status_code", data.get("status"))
    trace_id = data.get("trace_id")

    return ParsedLogEntry(
        timestamp=timestamp,
        level=level,
        service=service,
        message=message,
        latency_ms=float(latency) if latency is not None else None,
        status_code=int(status) if status is not None else None,
        trace_id=str(trace_id) if trace_id else None,
        raw_line=line,
        source_format="generic",
    )


def _parse_structured_line(line: str) -> ParsedLogEntry | None:
    """Parse generic structured text log line."""
    match = STRUCTURED_PATTERN.match(line)
    if not match:
        return None

    groups = match.groupdict()
    timestamp = _parse_timestamp(groups["timestamp"])
    if timestamp is None:
        return None

    latency_raw = groups.get("latency")
    status_raw = groups.get("status")

    return ParsedLogEntry(
        timestamp=timestamp,
        level=_normalize_level(groups["level"]),
        service=groups["service"],
        message=groups["message"],
        latency_ms=float(latency_raw) if latency_raw else None,
        status_code=int(status_raw) if status_raw else None,
        trace_id=groups.get("trace_id"),
        raw_line=line,
        source_format="generic",
    )


def parse_log_line(line: str) -> ParsedLogEntry | None:
    """Parse a single log line into structured fields."""
    stripped = line.strip()
    if not stripped:
        return None

    for parser in (
        _parse_azure_line,
        _parse_cloudwatch_line,
        _parse_k8s_line,
        _parse_json_line,
        _parse_structured_line,
    ):
        parsed = parser(stripped)
        if parsed is not None:
            return parsed

    return None
