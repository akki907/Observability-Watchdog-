"""Unit tests for log parser."""

from backend.ingestion.parser import parse_log_line


def test_parse_structured_log_line() -> None:
    """Parser extracts fields from structured text log."""
    line = (
        "2026-07-14T10:15:30.123456Z [ERROR] payment-api - "
        "Connection timeout latency=1520.5ms status=503 trace_id=abc123"
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.level == "ERROR"
    assert parsed.service == "payment-api"
    assert parsed.latency_ms == 1520.5
    assert parsed.status_code == 503
    assert parsed.trace_id == "abc123"
    assert parsed.source_format == "generic"


def test_parse_json_log_line() -> None:
    """Parser extracts fields from JSON log."""
    line = (
        '{"timestamp":"2026-07-14T10:15:30Z","level":"WARN","service":"gateway",'
        '"message":"Slow response","latency_ms":900,"status_code":200,"trace_id":"xyz"}'
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.level == "WARN"
    assert parsed.service == "gateway"
    assert parsed.latency_ms == 900.0
    assert parsed.source_format == "generic"


def test_parse_kubernetes_cri_line() -> None:
    """Parser extracts fields from Kubernetes CRI log line."""
    line = (
        '2026-07-14T10:15:30.123456789Z stdout F '
        '{"level":"ERROR","service":"payment-api","message":"Pod crash loop",'
        '"latency_ms":1500,"status_code":500,"trace_id":"k8s-001"}'
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.source_format == "k8s"
    assert parsed.level == "ERROR"
    assert parsed.service == "payment-api"
    assert parsed.message == "Pod crash loop"
    assert parsed.status_code == 500


def test_parse_kubernetes_docker_json_line() -> None:
    """Parser extracts fields from Kubernetes Docker JSON log driver line."""
    line = (
        '{"log":"{\\"level\\":\\"ERROR\\",\\"service\\":\\"gateway\\",'
        '\\"message\\":\\"Upstream unavailable\\",\\"status_code\\":502}\\n",'
        '"stream":"stderr","time":"2026-07-14T10:15:33.012345678Z"}'
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.source_format == "k8s"
    assert parsed.level == "ERROR"
    assert parsed.service == "gateway"
    assert parsed.status_code == 502


def test_parse_cloudwatch_tab_delimited_line() -> None:
    """Parser extracts fields from CloudWatch tab-delimited Lambda log."""
    line = (
        "2026-07-14T10:15:30.456Z\tabc123-request-id-001\tERROR\t"
        "Connection timeout to downstream payment service"
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.source_format == "cloudwatch"
    assert parsed.level == "ERROR"
    assert parsed.service == "aws-lambda"
    assert parsed.trace_id == "abc123-request-id-001"


def test_parse_cloudwatch_json_line() -> None:
    """Parser extracts fields from CloudWatch JSON export log."""
    line = (
        '{"@timestamp":"2026-07-14T10:15:32.345Z",'
        '"@message":"{\\"level\\":\\"ERROR\\",\\"service\\":\\"inventory-api\\",'
        '\\"message\\":\\"Database deadlock\\",\\"latency_ms\\":2100,\\"status_code\\":500}",'
        '"@logStream":"inventory-api/production"}'
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.source_format == "cloudwatch"
    assert parsed.level == "ERROR"
    assert parsed.service == "inventory-api"
    assert parsed.latency_ms == 2100.0


def test_parse_azure_monitor_json_line() -> None:
    """Parser extracts fields from Azure Monitor diagnostic JSON log."""
    line = (
        '{"time":"2026-07-14T10:15:31.456Z",'
        '"resourceId":"/subscriptions/sub-001/resourceGroups/rg-prod/providers/Microsoft.Web/sites/payment-api",'
        '"category":"AppServiceHTTPLogs","operationName":"POST /api/charge","level":"Error",'
        '"message":"Payment gateway timeout",'
        '"properties":{"ScStatus":503,"TimeTaken":5200,"RequestId":"azure-req-002"}}'
    )
    parsed = parse_log_line(line)

    assert parsed is not None
    assert parsed.source_format == "azure"
    assert parsed.level == "ERROR"
    assert parsed.service == "payment-api"
    assert parsed.status_code == 503
    assert parsed.latency_ms == 5200.0
    assert parsed.trace_id == "azure-req-002"


def test_parse_invalid_line_returns_none() -> None:
    """Invalid lines return None."""
    assert parse_log_line("") is None
    assert parse_log_line("not a valid log") is None
